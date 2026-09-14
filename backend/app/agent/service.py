import json
import logging
import os
import re
from time import perf_counter
from typing import Protocol
from concurrent.futures import ThreadPoolExecutor
from urllib3.exceptions import HTTPError as UpstreamHTTPError
from uuid import uuid4

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, BotoCoreError
from strands import Agent
from strands.hooks import BeforeModelCallEvent, HookRegistry
from strands.types.exceptions import EventLoopException
from strands.models import BedrockModel

from app.agent.prompts import SYSTEM_PROMPT, build_intake_prompt
from app.agent.schemas import IntakeExtraction, ModelExtraction
from app.tools.catalog import load_catalog
from app.domain.models import Provenance, ProvenanceRecord, SignSpecification


logger = logging.getLogger("uvicorn.error.intake")


class IntakeUnavailable(RuntimeError):
    """The model/runtime could not complete an extraction; no draft changes are saved."""


class IntakeAnalyzer(Protocol):
    def analyze(
        self,
        *,
        source_summary: str,
        current_specifications: list[SignSpecification] | None = None,
        clarification: str | None = None,
    ) -> IntakeExtraction: ...


class LocalIntakeAnalyzer:
    """Cost-free extractor for local demos; AWS deployments continue to use AgentCore."""

    _MATERIALS = {
        "non-glare acrylic": ("ACRYLIC-NG-125-48X96", 0.125),
        "non glare acrylic": ("ACRYLIC-NG-125-48X96", 0.125),
        "clear acrylic": ("ACRYLIC-CLEAR-125-48X96", 0.125),
        "aluminum composite": ("ACM-125", 0.125),
        "aluminum": ("ALUMINUM-125", 0.125),
        "polycarbonate": ("POLYCARBONATE-125", 0.125),
        "stainless steel": ("STAINLESS-125", 0.125),
        "expanded pvc": ("PVC-125", 0.125),
    }

    def analyze(
        self,
        *,
        source_summary: str,
        current_specifications: list[SignSpecification] | None = None,
        clarification: str | None = None,
    ) -> IntakeExtraction:
        provenance: list[ProvenanceRecord] = []
        starts = list(re.finditer(r"\b\d[\d,]*[ \t]+[^\n,.]*?signs?\b", source_summary, re.IGNORECASE))
        item_texts = [
            source_summary[match.start():(starts[index + 1].start() if index + 1 < len(starts) else len(source_summary))].strip()
            for index, match in enumerate(starts)
        ] or [source_summary]
        sign_items: list[SignSpecification] = []

        for index, item_text in enumerate(item_texts):
            text = f"{item_text}\n{clarification or ''}".strip()
            lowered = text.lower()
            base = current_specifications[index] if current_specifications and index < len(current_specifications) else None
            values = base.model_dump() if base else SignSpecification().model_dump()
            item_id = values.get("line_item_id") or f"S{index + 1:03d}"
            values["line_item_id"] = item_id

            def provided(field: str, value: object, explanation: str) -> None:
                values[field] = value
                provenance.append(ProvenanceRecord(field=f"{item_id}.{field}", source=Provenance.PROVIDED, explanation=explanation))

            description = re.search(r"\b\d[\d,]*[ \t]+([^,\n.]*?signs?)\b", item_text, re.IGNORECASE)
            if description:
                provided("description", description.group(1).strip(), "Sign description stated in the approved brief")
            quantity = re.search(r"\b(\d[\d,]*)[ \t]+[^\n,.]*?signs?\b", lowered)
            if quantity:
                provided("quantity", int(quantity.group(1).replace(",", "")), "Quantity stated in the approved brief")
            dimensions = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:in(?:ches?)?|[\"”])?\s*[x×]\s*(\d+(?:\.\d+)?)\s*(?:in(?:ches?)?|[\"”])?", lowered)
            if dimensions:
                provided("width_in", float(dimensions.group(1)), "Finished width stated in the approved brief")
                provided("height_in", float(dimensions.group(2)), "Finished height stated in the approved brief")
            for candidate in ("non-glare acrylic", "clear acrylic", "aluminum composite", "aluminum", "stainless steel", "polycarbonate", "expanded PVC"):
                if candidate.lower() in lowered:
                    provided("requested_material", candidate, "Material explicitly stated in this row")
                    break
            fraction = re.search(r"(\d+)\s*/\s*(\d+)[ -]*(?:inch|in\b)", lowered)
            explicit_thickness = float(fraction.group(1)) / float(fraction.group(2)) if fraction and int(fraction.group(2)) else None
            if explicit_thickness:
                provided("thickness_in", explicit_thickness, "Thickness explicitly stated in the brief")
            for material_name, (sku, thickness) in self._MATERIALS.items():
                if material_name in lowered and (explicit_thickness is None or explicit_thickness == thickness):
                    provided("panel_material_id", sku, f"Mapped '{material_name}' to the controlled material catalog")
                    provided("thickness_in", thickness, "Thickness taken from the controlled material catalog")
                    break
            if "paint" in lowered:
                provided("finish", "painted", "Painted finish stated in the approved brief")
                color = re.search(r"paint(?:ed)?(?:\s+(?:in|to))?\s+(black|white|red|blue|green|gray|grey|silver|gold)\b", lowered)
                if color:
                    provided("paint_color", color.group(1), "Paint color stated in the approved brief")
            paint_code = re.search(r"\b(?:paint(?:\s+code)?\s*)?([a-z]+-\d{2,})\b", text, re.IGNORECASE)
            if paint_code:
                provided("paint_code", paint_code.group(1).upper(), "Approved paint code stated in the brief or clarification")
            elif re.search(r"\b(?:paint(?:\s+code)?|colou?r)\s*(?:is|:)?\s*tbd\b", lowered):
                provided("paint_code", "TBD", "Paint code explicitly marked TBD by the estimator")
            if "raised acrylic" in lowered:
                provided("graphics_method", "raised acrylic letters", "Graphics method stated in the approved brief")
            if "raster braille" in lowered or "raster" in lowered and "braille" in lowered:
                provided("braille_method", "raster", "Braille method stated in the approved brief")
            if "interior" in lowered:
                provided("environment", "interior", "Installation environment stated in the approved brief")
            elif "exterior" in lowered:
                provided("environment", "exterior", "Installation environment stated in the approved brief")
            for surface in ("painted drywall", "drywall", "glass", "concrete", "masonry", "wood", "metal"):
                if surface in lowered:
                    provided("mounting_surface", surface, "Mounting surface stated in the brief or clarification")
                    break
            mounting = [label for label in ("VHB", "silicone", "studs", "standoffs", "anchors") if label.lower() in lowered]
            if mounting:
                provided("requested_mounting", mounting, "Requested mounting methods stated in the approved brief")
            sign_items.append(SignSpecification.model_validate(values))

        project_match = re.search(r"^\s*project\s*:\s*(.+)$", source_summary, re.IGNORECASE | re.MULTILINE)
        project_name = project_match.group(1).strip() if project_match else "Untitled signage project"
        customer = re.split(r"\s+[–—-]\s+", project_name, maxsplit=1)[0].strip() or None
        return IntakeExtraction(
            project_name=project_name,
            customer=customer,
            specification=sign_items[0],
            sign_items=sign_items,
            provenance=provenance,
            summary=source_summary.strip()[:500],
        )


def ground_explicit_facts(extraction, source_summary, clarification=None):
    """Resolve unambiguous single-item facts without inferring dimensions or set arithmetic."""
    # Catalog resolution is an exact lookup, not a model decision or substitution.
    def normalized(value):
        return re.sub(r"[-\s]+", " ", (value or "").strip().lower())
    catalog = load_catalog("materials.json")
    for item in extraction.sign_items:
        candidates = [m for m in catalog if normalized(m["material"]) == normalized(item.requested_material) and m["thickness_in"] == item.thickness_in]
        if item.panel_material_id is None and len(candidates) == 1:
            item.panel_material_id = candidates[0]["id"]
    if len(extraction.sign_items) != 1:
        # Match simple source rows by their own count AND dimensions before applying
        # literal checks; do not assume the model preserved ordering.
        starts = list(re.finditer(r"\b(\d[\d,]*)\s+[^\n,.]*?signs?\b", source_summary, re.I))
        segments = [source_summary[m.start():starts[i+1].start() if i+1 < len(starts) else len(source_summary)] for i,m in enumerate(starts)]
        for row in extraction.sign_items:
            matches = []
            for start, segment in zip(starts, segments):
                dims = re.search(r"\b(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)", segment, re.I)
                if dims and int(start.group(1).replace(",", "")) == row.quantity and float(dims.group(1)) == row.width_in and float(dims.group(2)) == row.height_in:
                    matches.append(segment)
            if len(matches) == 1:
                single = IntakeExtraction(project_name=extraction.project_name, summary=extraction.summary, sign_items=[row])
                ground_explicit_facts(single, matches[0])
                extraction.provenance.extend(single.provenance)
        extraction.specification = extraction.sign_items[0]
        return extraction
    row = extraction.sign_items[0]
    source = source_summary + "\n" + (clarification or "")
    if re.search(r"\bmiscellaneous fabrication\b", source, re.I):
        row.sign_family = "miscellaneous"
    colors = set(re.findall(r"\bpainted\s+(black|white|red|blue|green|gray|grey|silver|gold)\b", source, re.I))
    if len(colors) == 1 and row.paint_color is None:
        row.paint_color = next(iter(colors)).lower()
        extraction.provenance.append(ProvenanceRecord(field="paint_color", source=Provenance.PROVIDED, explanation="Paint color explicitly stated in the matching source row."))
    thicknesses = re.findall(r"\b(?:at|from|thickness(?: of| is)?)\s+(\d+\s*/\s*\d+|\d+(?:\.\d+)?)\s*[- ]*(?:inch(?:es)?|in\b)", source, re.I)
    values = set()
    for value in thicknesses:
        if "/" in value:
            numerator, denominator = value.split("/")
            if float(denominator) == 0:
                continue
            values.add(float(numerator) / float(denominator))
        else:
            values.add(float(value))
    if len(values) == 1 and next(iter(values)) > 0 and row.thickness_in is None:
        row.thickness_in = next(iter(values))
        row.requested_thickness_in = row.thickness_in
        extraction.provenance.append(ProvenanceRecord(field="thickness_in", source=Provenance.PROVIDED, explanation="Thickness explicitly stated in the approved text."))
    surfaces = set(re.findall(r"\b(?:on|mounted to|mount to|mounting surface(?: is|:))\s+(painted drywall|painted metal|drywall|glass|concrete|masonry|wood|metal)\b", source, re.I))
    if len(surfaces) == 1 and row.mounting_surface is None:
        row.mounting_surface = next(iter(surfaces)).lower()
        extraction.provenance.append(ProvenanceRecord(field="mounting_surface", source=Provenance.PROVIDED, explanation="Mounting surface explicitly stated in the approved text."))
    number_words = r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|dozen|pair|single|couple)\b"
    if row.sign_family == "miscellaneous" and not re.search(r"\d", source) and not re.search(number_words, source, re.I):
        row.quantity = None
        extraction.provenance = [record for record in extraction.provenance if not re.search(r"(?:^|\.)quantity$", record.field)]
    if row.sign_family == "acrylic_letters" and not re.search(r"\bsets?\b", source, re.I):
        pattern = r"\b(\d[\d,]*)\s+(?:acrylic\s+)?letters\b"
        matches = re.findall(pattern, clarification or "", re.I) or re.findall(pattern, source_summary, re.I)
        if len(matches) == 1:
            count = int(matches[0].replace(",", ""))
            if count > 0:
                row.letter_count = count
                extraction.provenance.append(ProvenanceRecord(field="letter_count", source=Provenance.PROVIDED, explanation="Individual letter count explicitly stated in the approved text."))
    extraction.specification = row
    return extraction


class ExtractionCallBudget:
    """Stop structured-output repair loops; an estimator can retry a failed extraction."""
    def __init__(self):
        self.started = perf_counter()
        self.calls = 0

    def register_hooks(self, registry: HookRegistry, **kwargs):
        registry.add_callback(BeforeModelCallEvent, self.before_model)

    def before_model(self, event):
        if self.calls >= 4 or perf_counter() - self.started >= 35:
            raise IntakeUnavailable("Extraction exceeded its model-call budget. Please retry the brief.")
        self.calls += 1


class StrandsIntakeAnalyzer:
    """Strands-backed extraction boundary; deterministic planning happens after extraction."""

    def __init__(self, model_id: str | None = None) -> None:
        self.model_id = model_id or os.getenv("BEDROCK_MODEL_ID")

    def _new_agent(self):
        config = {"temperature": 0, "max_tokens": 5000}
        if self.model_id:
            config["model_id"] = self.model_id
        if self.model_id and "amazon.nova" in self.model_id:
            config["additional_request_fields"] = {"inferenceConfig": {"topK": 1}}
        model = BedrockModel(boto_client_config=Config(connect_timeout=5, read_timeout=25, retries={"total_max_attempts": 1, "mode": "standard"}), **config)
        return Agent(
            name="signflow_intake",
            retry_strategy=None,
            hooks=[ExtractionCallBudget()],
            description="Extracts structured facts from estimator-approved sign project briefs.",
            model=model,
            system_prompt=SYSTEM_PROMPT,
            structured_output_prompt=("Call the structured output tool using the ORIGINAL approved brief and latest clarification, "
                "not a summary of your previous response. Recheck all stated counts, dimensions, materials, "
                "letter counts, depths and fabrication methods against the original text. Preserve exact catalog IDs "
                "when explicitly supplied. Populate absent values with null and absent lists with []."),
            tools=[],
            callback_handler=None,
            trace_attributes={"application": "signflow", "workflow": "project_intake"},
        )

    def analyze(self, *, source_summary: str, current_specifications=None, clarification=None) -> IntakeExtraction:
        # Split only explicit one-item paragraphs. Keep ambiguous prose and all
        # human-edit follow-ups in the existing whole-context extraction path.
        paragraphs = re.split(r"\n\s*\n", source_summary.strip())
        starts_item = lambda text: bool(re.match(r"^\d[\d,]*\s+[^\n.]*?\b(?:signs?|plaques?)\b", text, re.I))
        first = next((i for i, text in enumerate(paragraphs) if starts_item(text)), len(paragraphs))
        items = paragraphs[first:]
        if current_specifications or clarification or len(items) <= 4 or not all(starts_item(text) for text in items):
            return self._analyze_single(source_summary=source_summary, current_specifications=current_specifications, clarification=clarification)
        header = "\n\n".join(paragraphs[:first])
        batches = [items[i:i+4] for i in range(0, len(items), 4)]
        def extract(batch):
            result = self._analyze_single(source_summary="\n\n".join([header, *batch]))
            if len(result.sign_items) != len(batch):
                raise IntakeUnavailable("Extraction did not preserve every source row. Please retry the brief.")
            return result
        # A failed batch prevents project creation; never return a partial schedule.
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(extract, batches))
        rows, provenance = [], []
        for result in results:
            offset = len(rows)
            for row in result.sign_items:
                row.line_item_id = f"S{len(rows)+1:03d}"
                rows.append(row)
            for record in result.provenance:
                field = re.sub(r"sign_items\[(\d+)\]", lambda m: f"sign_items[{int(m[1])+offset}]", record.field)
                provenance.append(record.model_copy(update={"field":field}))
        logger.info("intake_batches count=%s rows=%s", len(batches), len(rows))
        return IntakeExtraction(project_name=results[0].project_name, customer=results[0].customer,
            sign_items=rows, provenance=provenance, summary=f"{len(rows)} sign schedule items extracted from the approved brief.")

    def _analyze_single(
        self,
        *,
        source_summary: str,
        current_specifications: list[SignSpecification] | None = None,
        clarification: str | None = None,
    ) -> IntakeExtraction:
        prompt = build_intake_prompt(
            source_summary=source_summary,
            current_specification_json=(
                json.dumps([item.model_dump(mode="json") for item in current_specifications], indent=2)
                if current_specifications else None
            ),
            clarification=clarification,
        )
        for attempt in range(2):
            # A failed tool call can leave incomplete messages in the agent history.
            # The prompt already contains all saved project state, so start fresh.
            agent = self._new_agent()
            started = perf_counter()
            try:
                result = agent(prompt, structured_output_model=ModelExtraction)
            except ClientError as error:
                code = error.response.get("Error", {}).get("Code")
                if attempt == 0 and code in {"modelStreamErrorException", "ModelErrorException"}:
                    logger.warning("Retrying intake after malformed model response: %s", code)
                    continue
                raise IntakeUnavailable("Model inference could not complete") from error
            except (BotoCoreError, EventLoopException, UpstreamHTTPError) as error:
                raise IntakeUnavailable("Model inference could not complete. Please retry the brief.") from error
            finally:
                logger.info("intake_model attempt=%s elapsed_seconds=%.3f", attempt + 1, perf_counter() - started)
            metrics = getattr(result, "metrics", None)
            if metrics is not None:
                logger.info("intake_model cycles=%s usage=%s", getattr(metrics, "cycle_count", None), getattr(metrics, "accumulated_usage", None))
            if result.structured_output is None:
                if attempt == 0:
                    continue
                raise IntakeUnavailable("The model returned no structured extraction")
            extraction = IntakeExtraction.model_validate(result.structured_output.model_dump())
            return extraction if current_specifications else ground_explicit_facts(extraction, source_summary, clarification)
        raise IntakeUnavailable("Model inference could not complete")


class AgentCoreIntakeAnalyzer:
    """Invokes the isolated Strands container through Amazon Bedrock AgentCore Runtime."""

    def __init__(self, runtime_arn: str, region_name: str | None = None) -> None:
        self.runtime_arn = runtime_arn
        self.client = boto3.client(
            "bedrock-agentcore", region_name=region_name,
            config=Config(connect_timeout=10, read_timeout=180, retries={"total_max_attempts": 1}),
        )

    def analyze(
        self,
        *,
        source_summary: str,
        current_specifications: list[SignSpecification] | None = None,
        clarification: str | None = None,
    ) -> IntakeExtraction:
        payload = {
            "source_summary": source_summary,
            "current_specifications": (
                [item.model_dump(mode="json") for item in current_specifications]
                if current_specifications else None
            ),
            "clarification": clarification,
        }
        started = perf_counter()
        try:
            response = self.client.invoke_agent_runtime(
                agentRuntimeArn=self.runtime_arn,
                runtimeSessionId=f"signflow-{uuid4().hex}",
                qualifier="DEFAULT",
                payload=json.dumps(payload),
            )
            response_payload = json.loads(response["response"].read())
        except (ClientError, BotoCoreError) as error:
            raise IntakeUnavailable("Agent runtime could not complete inference") from error
        finally:
            logger.info("intake_runtime elapsed_seconds=%.3f", perf_counter() - started)
        return IntakeExtraction.model_validate(response_payload)
