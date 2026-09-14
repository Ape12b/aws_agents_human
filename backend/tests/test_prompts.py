import json

from app.agent.prompts import build_intake_prompt
from app.tools.catalog import load_catalog


def test_intake_and_clarification_receive_current_catalogs(monkeypatch):
    catalog = [{"id": "TEST-STOCK", "material": "test panel", "thickness_in": 0.125}]
    monkeypatch.setattr("app.agent.prompts.load_catalog", lambda _: catalog)
    prompt = build_intake_prompt(
        source_summary="A test brief", current_specification_json="[]", clarification="Use test panel"
    )
    assert json.dumps(catalog, indent=2) in prompt
    assert "A test brief" in prompt
    assert "Use test panel" in prompt
