import pytest
from fastapi.testclient import TestClient
from app.agent.schemas import IntakeExtraction
from app.domain.models import SignSpecification
from app.main import create_app
from app.repositories.projects import SQLiteProjectRepository
from app.services.projects import ProjectService
from app.tools.sheet_material import calculate_mixed_sheet_material
from app.tools.genetic_nesting import Part, decode_layout


class Extractor:
    def analyze(self, **kwargs):
        return IntakeExtraction(project_name="Mixed sheet", summary="Two rows", sign_items=[
            SignSpecification(line_item_id="S001", description="100 room identification signs, 8 x 10 inches, non-glare acrylic", requested_material="non-glare acrylic", quantity=100, width_in=8, height_in=10, thickness_in=.125, panel_material_id="ACRYLIC-NG-125-48X96"),
            SignSpecification(line_item_id="S002", description="200 wayfinding signs, 60 x 10 inches, aluminum", requested_material="aluminum", quantity=200, width_in=60, height_in=10, thickness_in=.125, panel_material_id="ALUMINUM-125"),
        ])


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(ProjectService(SQLiteProjectRepository(str(tmp_path / "sheet.db")), Extractor())))


def create(client):
    response = client.post("/projects/intake", json={"source_summary": "100 room signs and 200 wayfinding signs from the reviewed brief"})
    assert response.status_code == 201
    return response.json()


def save(client, project, approvals=()):
    response = client.patch(f"/projects/{project['id']}/sheet", json={"version": project["version"], "sign_items": project["sign_items"], "approve_material_changes": list(approvals)})
    assert response.status_code == 200, response.text
    return response.json()


def gauge(client, p):
    r = client.post(f"/projects/{p['id']}/gauge", json={"version": p["version"]})
    assert r.status_code == 200, r.text
    return r.json()


def test_intake_is_editable_sheet_without_any_calculation(client, monkeypatch):
    monkeypatch.setattr("app.services.projects.build_canonical_plan", lambda *a, **k: pytest.fail("intake must not plan"))
    p = create(client)
    assert p["status"] == "draft"
    assert p["plan"]["sheet_calculations"] == []
    assert [i["description"] for i in p["sign_items"]] == ["room identification signs", "wayfinding signs"]
    p["sign_items"][0]["width_in"] = None
    p = save(client, p)
    assert p["sign_items"][0]["width_in"] is None
    p = gauge(client, p)
    assert "S001" in p["gauging_issues"]
    assert len(p["plan"]["sheet_calculations"]) == 1
    assert p["plan"]["sheet_calculations"][0]["quantity"] == 200


def test_material_conflict_requires_specific_human_approval(client):
    p = create(client)
    p["sign_items"][1]["panel_material_id"] = "ACRYLIC-NG-125-48X96"
    p["sign_items"][1]["requested_material"] = "non-glare acrylic" # cannot overwrite source request
    p = save(client, p)
    assert p["sign_items"][1]["requested_material"] == "aluminum"
    assert "S002" in p["material_conflicts"]
    p = gauge(client, p)
    assert "S002" in p["gauging_issues"]
    p = save(client, p, ["S002"])
    assert not p["material_conflicts"]
    assert any(e["event"] == "material_change_approved" for e in p["audit_events"])
    p = gauge(client, p)
    assert not p["gauging_issues"]
    p["sign_items"][1]["panel_material_id"] = "ACRYLIC-CLEAR-125-48X96"
    p = save(client, p)
    assert "S002" in p["material_conflicts"]
    assert p["plan"]["sheet_calculations"] == []


def test_stock_research_gated_to_oversized_items_and_custom_stock(client, monkeypatch):
    calls = []
    monkeypatch.setattr("app.services.projects.StockResearchAgent.search", lambda self, **kw: calls.append(kw) or [{"title": "Supplier", "url": "https://example.com/stock", "status": "Unverified"}])
    p = create(client)
    assert client.post(f"/projects/{p['id']}/stock-research", json={"version":p["version"]}).status_code == 422
    assert calls == []
    # This fits 5 x 10, so it must not cause an online search.
    p["sign_items"][1].update(width_in=55, height_in=110, quantity=1)
    p = save(client, p)
    p = gauge(client, p)
    assert any(c["stock_width_in"] == 60 for c in p["plan"]["sheet_calculations"])
    assert calls == []
    assert client.post(f"/projects/{p['id']}/stock-research", json={"version":p["version"]}).status_code == 422
    p["sign_items"][1].update(width_in=70, height_in=130)
    p = gauge(client, save(client, p))
    assert "S002" in p["gauging_issues"] and "S001" not in p["gauging_issues"]
    p = client.post(f"/projects/{p['id']}/stock-research", json={"version":p["version"]}).json()
    assert len(calls) == 1 and calls[0]["material"] == "aluminum"
    assert p["stock_research"]["S002"][0]["url"] == "https://example.com/stock"
    assert p["sign_items"][1]["custom_stock_width_in"] is None
    p["sign_items"][1].update(custom_stock_width_in=72, custom_stock_height_in=144, custom_stock_source="Supplier confirmed 72 x 144 aluminum, 1/8 in")
    p = gauge(client, save(client, p))
    assert not p["gauging_issues"]
    assert any(c["stock_width_in"] == 72 for c in p["plan"]["sheet_calculations"])


def test_invalid_or_stale_save_leaves_saved_sheet_unchanged(client):
    p = create(client)
    bad = [dict(i) for i in p["sign_items"]]
    bad[0]["quantity"] = -1
    r = client.patch(f"/projects/{p['id']}/sheet", json={"version":p["version"],"sign_items":bad})
    assert r.status_code == 422
    assert client.get(f"/projects/{p['id']}").json() == p
    saved = save(client,p)
    r = client.patch(f"/projects/{p['id']}/sheet", json={"version":p["version"],"sign_items":p["sign_items"]})
    assert r.status_code == 409
    assert client.get(f"/projects/{p['id']}").json() == saved


def test_rotation_repair_both_genes_and_layout_geometry():
    for flag in (0, 1):
        _, placements, _ = decode_layout([0],[flag],[Part(60,10)],47.5,95.5,.125)
        assert placements[0].rotated
        assert placements[0].width == 10
    with pytest.raises(ValueError):
        decode_layout([0],[0],[Part(60,10,False)],47.5,95.5,.125)
    result = calculate_mixed_sheet_material(material_id="TEST", part_batches=[("S001",8,10,10,True),("S002",60,10,20,True)])
    assert len(result.placements) == 30
    for p in result.placements:
        assert p.x_in >= .25 and p.y_in >= .25
        assert p.x_in+p.width_in <= 47.75 and p.y_in+p.height_in <= 95.75
    for i, a in enumerate(result.placements):
        for b in result.placements[i+1:]:
            if a.sheet_id == b.sheet_id:
                assert a.x_in+a.width_in+.125 <= b.x_in or b.x_in+b.width_in+.125 <= a.x_in or a.y_in+a.height_in+.125 <= b.y_in or b.y_in+b.height_in+.125 <= a.y_in


def test_all_catalog_materials_offer_both_standard_sizes(client):
    for m in client.get("/materials").json():
        assert {(s["width_in"],s["height_in"]) for s in m["stock_sizes"]} == {(48,96),(60,120)}


def test_special_sign_families_gauge_actual_panel_or_letter_count():
    from app.services.gauging import gauge
    box = SignSpecification(line_item_id="BOX", sign_family="sign_box", quantity=2, face_count=2, width_in=8, height_in=10, panel_material_id="ALUMINUM-125")
    letters = SignSpecification(line_item_id="LETTERS", sign_family="acrylic_letters", quantity=1, letter_count=12, max_letter_width_in=2, max_letter_height_in=3, panel_material_id="ACRYLIC-NG-125-48X96")
    plan, issues, oversized = gauge([box, letters], {})
    assert not issues and not oversized
    assert [c.quantity for c in plan.sheet_calculations] == [4, 12]
    assert box.quantity == 2


def test_source_thickness_cannot_be_overwritten_and_approval_updates_used_stock(client):
    p = create(client)
    p["sign_items"][1]["requested_thickness_in"] = .25
    p["sign_items"][1]["thickness_in"] = .25
    p = save(client, p)
    assert p["sign_items"][1]["requested_thickness_in"] == .125
    # A user-specified thickness differing from selected stock still needs correction.
    assert "S002" in p["material_conflicts"]
    p = save(client, p, ["S002"])
    assert p["sign_items"][1]["thickness_in"] == .125
    assert not p["material_conflicts"]


def test_uniform_rotation_baseline_prevents_unnecessary_stock_sheets():
    result = calculate_mixed_sheet_material(material_id="ALUMINUM-125", part_batches=[("PANELS",30,40,20,True)])
    # 40 x 30 blanks fit three high on 47.5 x 95.5 usable stock.
    assert result.sheets_required == 7
    assert len(result.placements) == 20
    assert all(p.rotated for p in result.placements)
    assert max(p.y_in + p.height_in for p in result.placements) <= 95.75
