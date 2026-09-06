import json
import os
import re
from typing import Protocol
from uuid import uuid4

import boto3
from strands import Agent
from strands.models import BedrockModel

from app.agent.prompts import SYSTEM_PROMPT, build_intake_prompt
from app.agent.schemas import IntakeExtraction
from app.agent.tools import AGENT_TOOLS
from app.domain.models import Provenance, ProvenanceRecord, SignSpecification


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
            for material_name, (sku, thickness) in self._MATERIALS.items():
                if material_name in lowered:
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


class StrandsIntakeAnalyzer:
    """Strands-backed extraction boundary; deterministic planning happens after extraction."""

    def __init__(self, model_id: str | None = None) -> None:
        configured_model_id = model_id or os.getenv("BEDROCK_MODEL_ID")
        model = BedrockModel(model_id=configured_model_id) if configured_model_id else None
        self._agent = Agent(
            name="signflow_intake",
            description="Structures estimator-approved sign project briefs and selects planning tools.",
            model=model,
            system_prompt=SYSTEM_PROMPT,
            tools=AGENT_TOOLS,
            callback_handler=None,
            trace_attributes={"application": "signflow", "workflow": "project_intake"},
        )

    def analyze(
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
        result = self._agent(prompt, structured_output_model=IntakeExtraction)
        if result.structured_output is None:
            raise RuntimeError("The Strands agent returned no structured intake extraction")
        return result.structured_output


class AgentCoreIntakeAnalyzer:
    """Invokes the isolated Strands container through Amazon Bedrock AgentCore Runtime."""

    def __init__(self, runtime_arn: str, region_name: str | None = None) -> None:
        self.runtime_arn = runtime_arn
        self.client = boto3.client("bedrock-agentcore", region_name=region_name)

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
        response = self.client.invoke_agent_runtime(
            agentRuntimeArn=self.runtime_arn,
            runtimeSessionId=f"signflow-{uuid4().hex}",
            qualifier="DEFAULT",
            payload=json.dumps(payload),
        )
        response_payload = json.loads(response["response"].read())
        return IntakeExtraction.model_validate(response_payload)
