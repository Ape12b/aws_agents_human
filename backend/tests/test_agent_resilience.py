from types import SimpleNamespace

import pytest
from botocore.exceptions import ClientError, EventStreamError

from app.agent.schemas import IntakeExtraction
from app.agent.service import StrandsIntakeAnalyzer, IntakeUnavailable, AgentCoreIntakeAnalyzer
from app.domain.models import SignSpecification


def result():
    return SimpleNamespace(structured_output=IntakeExtraction(
        project_name="Test", summary="Test", specification=SignSpecification(quantity=100)
    ))


def test_malformed_tool_call_retries_with_fresh_agent(monkeypatch):
    instances = []
    def make_agent():
        number = len(instances)
        def invoke(*args, **kwargs):
            if number == 0:
                raise EventStreamError({"Error": {"Code": "modelStreamErrorException", "Message": "invalid ToolUse"}}, "ConverseStream")
            return result()
        instances.append(invoke)
        return invoke
    analyzer = StrandsIntakeAnalyzer()
    monkeypatch.setattr(analyzer, "_new_agent", make_agent)
    assert analyzer.analyze(source_summary="Test brief").specification.quantity == 100
    assert len(instances) == 2
    analyzer.analyze(source_summary="Different project")
    assert len(instances) == 3


@pytest.mark.parametrize("code,attempts", [("modelStreamErrorException", 2), ("AccessDeniedException", 1)])
def test_inference_failure_is_bounded(monkeypatch, code, attempts):
    calls = []
    def fail(*args, **kwargs):
        calls.append(1)
        raise ClientError({"Error": {"Code": code, "Message": "private upstream details"}}, "ConverseStream")
    analyzer = StrandsIntakeAnalyzer()
    monkeypatch.setattr(analyzer, "_new_agent", lambda: fail)
    with pytest.raises(IntakeUnavailable):
        analyzer.analyze(source_summary="Test brief")
    assert len(calls) == attempts


def test_nova_uses_greedy_decoding_and_larger_output(monkeypatch):
    configs = []
    monkeypatch.setattr("app.agent.service.BedrockModel", lambda **kwargs: configs.append(kwargs))
    monkeypatch.setattr("app.agent.service.Agent", lambda **kwargs: kwargs)
    agent = StrandsIntakeAnalyzer("us.amazon.nova-lite-v1:0")._new_agent()
    assert agent["tools"] == []
    assert configs[0]["temperature"] == 0
    assert configs[0]["max_tokens"] == 5000
    assert configs[0]["additional_request_fields"] == {"inferenceConfig": {"topK": 1}}


def test_agentcore_failure_is_translated(monkeypatch):
    class Client:
        def invoke_agent_runtime(self, **kwargs):
            raise ClientError({"Error": {"Code": "RuntimeClientError", "Message": "runtime 500"}}, "InvokeAgentRuntime")
    monkeypatch.setattr("app.agent.service.boto3.client", lambda *args, **kwargs: Client())
    with pytest.raises(IntakeUnavailable):
        AgentCoreIntakeAnalyzer("test").analyze(source_summary="Test brief")


def test_agentcore_read_timeout_becomes_recoverable_failure(monkeypatch):
    from botocore.exceptions import ReadTimeoutError
    configs = []
    class Body:
        def read(self):
            raise ReadTimeoutError(endpoint_url="https://runtime")
    class Client:
        def invoke_agent_runtime(self, **kwargs):
            return {"response": Body()}
    def make_client(*args, **kwargs):
        configs.append(kwargs["config"])
        return Client()
    monkeypatch.setattr("app.agent.service.boto3.client", make_client)
    with pytest.raises(IntakeUnavailable):
        AgentCoreIntakeAnalyzer("test").analyze(source_summary="Test brief")
    assert configs[0].read_timeout == 180
    assert configs[0].retries["total_max_attempts"] == 1


def test_model_extraction_normalizes_null_and_legacy_item():
    from app.agent.schemas import ModelExtraction
    extracted = ModelExtraction.model_validate({
        "project_name": "Mixed materials", "summary": "Two signs",
        "sign_items": [{
            "description": "Aluminum sign", "requested_material": "aluminum", "panel_material_id": "null",
            "thickness_in": 0.125, "finish": "painted", "graphics_method": "raised acrylic letters",
            "braille_method": "raster", "paint_color": "black", "paint_code": "null",
            "letter_count": None, "max_letter_width_in": None, "max_letter_height_in": None,
            "mounting_surface": None, "quantity": 200, "width_in": 60, "height_in": 10,
        }],
    })
    result = IntakeExtraction.model_validate(extracted.model_dump())
    assert result.sign_items[0].panel_material_id is None
    assert result.sign_items[0].paint_code is None
    assert result.specification == result.sign_items[0]


def test_network_timeout_does_not_retry_or_expose_upstream_details(monkeypatch):
    from botocore.exceptions import ReadTimeoutError
    calls = []
    def fail(*args, **kwargs):
        calls.append(1)
        raise ReadTimeoutError(endpoint_url="https://private-inference-endpoint")
    analyzer = StrandsIntakeAnalyzer()
    monkeypatch.setattr(analyzer, "_new_agent", lambda: fail)
    with pytest.raises(IntakeUnavailable, match="Model inference could not complete"):
        analyzer.analyze(source_summary="Approved brief")
    assert len(calls) == 1


def test_transport_and_sdk_retries_are_bounded(monkeypatch):
    configs = []
    monkeypatch.setattr("app.agent.service.BedrockModel", lambda **kw: configs.append(kw))
    monkeypatch.setattr("app.agent.service.Agent", lambda **kw: kw)
    agent = StrandsIntakeAnalyzer("us.amazon.nova-lite-v1:0")._new_agent()
    assert agent["retry_strategy"] is None
    transport = configs[0]["boto_client_config"]
    assert transport.connect_timeout == 5
    assert transport.read_timeout == 25
    assert transport.retries["total_max_attempts"] == 1


def test_structured_extraction_repair_loop_is_bounded():
    from app.agent.service import ExtractionCallBudget
    budget = ExtractionCallBudget()
    for _ in range(4):
        budget.before_model(None)
    with pytest.raises(IntakeUnavailable, match="model-call budget"):
        budget.before_model(None)


def test_model_call_budget_checks_elapsed_time(monkeypatch):
    from app.agent.service import ExtractionCallBudget
    now = [10.0]
    monkeypatch.setattr("app.agent.service.perf_counter", lambda: now[0])
    budget = ExtractionCallBudget()
    now[0] = 46.0
    with pytest.raises(IntakeUnavailable):
        budget.before_model(None)


def test_wrapped_call_budget_becomes_recoverable_failure(monkeypatch):
    from strands.types.exceptions import EventLoopException
    def fail(*args, **kwargs):
        raise EventLoopException(IntakeUnavailable("model-call budget"))
    analyzer = StrandsIntakeAnalyzer()
    monkeypatch.setattr(analyzer, "_new_agent", lambda: fail)
    with pytest.raises(IntakeUnavailable, match="retry the brief"):
        analyzer.analyze(source_summary="Approved brief")


def test_partial_extraction_keeps_absent_facts_missing():
    from app.agent.schemas import ModelExtraction
    result = ModelExtraction.model_validate({"project_name":"Brackets", "summary":"Custom fabrication", "sign_items":[{"description":"brackets", "sign_family":"miscellaneous", "requested_material":"aluminum plate", "custom_operations":["Waterjet","Brake"]}]})
    row = result.sign_items[0]
    assert row.quantity is None and row.width_in is None and row.height_in is None
    assert row.paint_color is None and row.braille_method is None


def test_explicit_letter_counts_and_unknown_job_quantities_are_grounded():
    from app.agent.service import ground_explicit_facts
    letters = IntakeExtraction(project_name="Letters", summary="Letters", sign_items=[SignSpecification(sign_family="acrylic_letters", quantity=27)])
    assert ground_explicit_facts(letters, "Cut 27 acrylic letters.").sign_items[0].letter_count == 27
    sets = IntakeExtraction(project_name="Sets", summary="Sets", sign_items=[SignSpecification(sign_family="acrylic_letters", quantity=2)])
    assert ground_explicit_facts(sets, "Two sets of 27 acrylic letters.").sign_items[0].letter_count is None
    custom = IntakeExtraction(project_name="Custom", summary="Custom", sign_items=[SignSpecification(sign_family="miscellaneous", quantity=1)])
    assert ground_explicit_facts(custom, "Fabricate aluminum brackets. Waterjet, Brake, Weld.").sign_items[0].quantity is None
    custom.sign_items[0].quantity = 5
    assert ground_explicit_facts(custom, "Fabricate five brackets.").sign_items[0].quantity == 5


def test_explicit_thickness_is_preserved_without_guessing():
    from app.agent.service import ground_explicit_facts
    def extraction():
        return IntakeExtraction(project_name="Panel",summary="Panel",sign_items=[SignSpecification(quantity=2)])
    assert ground_explicit_facts(extraction(), "Build signs, 24 x 36 inches, using acrylic at 0.125 inch.").sign_items[0].thickness_in == .125
    assert ground_explicit_facts(extraction(), "Build signs from 1/8-inch aluminum.").sign_items[0].thickness_in == .125
    assert ground_explicit_facts(extraction(), "Build signs, 24 x 36 inches.").sign_items[0].thickness_in is None
    assert ground_explicit_facts(extraction(), "Panel at 0.125 inch and trim at 0.25 inch.").sign_items[0].thickness_in is None


def test_mounting_source_check_requires_explicit_unambiguous_surface():
    from app.agent.service import ground_explicit_facts
    def extraction():
        return IntakeExtraction(project_name="Panel",summary="Panel",sign_items=[SignSpecification(quantity=2)])
    assert ground_explicit_facts(extraction(), "Interior on painted metal.").sign_items[0].mounting_surface == "painted metal"
    assert ground_explicit_facts(extraction(), "Interior metal signs.").sign_items[0].mounting_surface is None
    assert ground_explicit_facts(extraction(), "Some on glass and others on wood.").sign_items[0].mounting_surface is None


def test_catalog_lookup_and_source_checks_do_not_mix_rows():
    from app.agent.service import ground_explicit_facts
    aluminum = SignSpecification(quantity=200,width_in=60,height_in=10,requested_material="aluminum",thickness_in=.125)
    acrylic = SignSpecification(quantity=100,width_in=8,height_in=10,requested_material="non-glare acrylic",thickness_in=.125)
    extraction = IntakeExtraction(project_name="Mixed",summary="Mixed",sign_items=[aluminum,acrylic])
    ground_explicit_facts(extraction,"100 room identification signs, 8 x 10 inches, non-glare acrylic and painted black.\n200 wayfinding signs, 60 x 10 inches, aluminum with printed graphics.")
    assert aluminum.panel_material_id == "ALUMINUM-125" and aluminum.paint_color is None
    assert acrylic.panel_material_id == "ACRYLIC-NG-125-48X96" and acrylic.paint_color == "black"
    brass = SignSpecification(requested_material="brass",thickness_in=.25)
    ground_explicit_facts(IntakeExtraction(project_name="Brass",summary="Brass",sign_items=[brass]),"Brass signs")
    assert brass.panel_material_id is None


def test_large_explicit_brief_batches_keep_order_and_context(monkeypatch):
    import re
    analyzer = StrandsIntakeAnalyzer()
    def extract(*, source_summary, **kwargs):
        assert "Project: Large" in source_summary
        quantities = [int(x) for x in re.findall(r"(?m)^(\d+) room signs", source_summary)]
        assert len(quantities) <= 4
        return IntakeExtraction(project_name="Large", summary="Batch", sign_items=[SignSpecification(quantity=q, line_item_id="1") for q in quantities])
    monkeypatch.setattr(analyzer, "_analyze_single", extract)
    result = analyzer.analyze(source_summary="Project: Large\n\n" + "\n\n".join(f"{i} room signs, 8 x 10 inches." for i in range(1,21)))
    assert [r.quantity for r in result.sign_items] == list(range(1,21))
    assert len({r.line_item_id for r in result.sign_items}) == 20


def test_large_brief_missing_batch_row_fails_atomically(monkeypatch):
    analyzer = StrandsIntakeAnalyzer()
    monkeypatch.setattr(analyzer, "_analyze_single", lambda **kw: IntakeExtraction(project_name="Bad", summary="Bad", sign_items=[SignSpecification(quantity=1)]))
    with pytest.raises(IntakeUnavailable, match="every source row"):
        analyzer.analyze(source_summary="\n\n".join(f"{i} room signs, 8 x 10 inches." for i in range(1,9)))


def test_stream_read_timeout_is_retryable_intake_error(monkeypatch):
    from urllib3.exceptions import ReadTimeoutError
    analyzer = StrandsIntakeAnalyzer()
    def fail(*args, **kwargs): raise ReadTimeoutError(None, None, "private upstream detail")
    monkeypatch.setattr(analyzer, "_new_agent", lambda: fail)
    with pytest.raises(IntakeUnavailable): analyzer.analyze(source_summary="One brief")


def test_batching_retains_whole_context_for_followups_and_trailing_notes(monkeypatch):
    analyzer = StrandsIntakeAnalyzer()
    seen = []
    def extract(**kwargs):
        seen.append(kwargs)
        return IntakeExtraction(project_name="Whole", summary="Whole", sign_items=[SignSpecification(quantity=1)])
    monkeypatch.setattr(analyzer, "_analyze_single", extract)
    brief = "\n\n".join(f"{i} room signs, 8 x 10 inches." for i in range(1,9))
    analyzer.analyze(source_summary=brief, clarification="Change every finish to black")
    analyzer.analyze(source_summary=brief+"\n\nAll rows use the special finish below.")
    assert len(seen) == 2
    assert seen[0]["clarification"] == "Change every finish to black"
    assert seen[1]["source_summary"].endswith("All rows use the special finish below.")
