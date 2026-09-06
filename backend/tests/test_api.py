from pathlib import Path

from fastapi.testclient import TestClient

from app.agent.schemas import IntakeExtraction
from app.agent.service import LocalIntakeAnalyzer
from app.domain.models import Provenance, ProvenanceRecord, SignSpecification
from app.main import create_app
from app.repositories.projects import SQLiteProjectRepository
from app.services.projects import ProjectService


class FakeAnalyzer:
    def analyze(self, *, source_summary, current_specifications=None, clarification=None):
        specification = SignSpecification(
            quantity=100,
            width_in=8,
            height_in=10,
            panel_material_id="ACRYLIC-NG-125-48X96",
            thickness_in=0.125,
            finish="painted",
            paint_color="black",
            paint_code="P-100" if clarification else None,
            graphics_method="raised acrylic letters",
            braille_method="raster",
            environment="interior",
            mounting_surface="painted drywall" if clarification else None,
            requested_mounting=["VHB", "silicone"],
        )
        return IntakeExtraction(
            project_name="NYU Floor 4",
            customer="NYU Langone",
            specification=specification,
            provenance=[ProvenanceRecord(
                field="quantity", source=Provenance.PROVIDED, explanation="Estimator brief"
            )],
            summary="Room identification signs",
        )


def client_for(tmp_path: Path) -> TestClient:
    service = ProjectService(SQLiteProjectRepository(str(tmp_path / "test.db")), FakeAnalyzer())
    return TestClient(create_app(service))


def test_full_project_lifecycle_and_inventory_block(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    response = client.post("/projects/intake", json={
        "source_summary": "Estimator-approved summary for 100 room identification signs."
    })
    assert response.status_code == 201
    project = response.json()
    project_id = project["id"]
    assert project["status"] == "needs_information"

    response = client.post(
        f"/projects/{project_id}/clarifications",
        json={"clarification": "Painted drywall; use approved paint P-100."},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ready_for_review"

    response = client.post(
        f"/projects/{project_id}/approve", json={"actor_id": "estimator-1"}
    )
    assert response.json()["status"] == "approved"

    response = client.post(
        f"/projects/{project_id}/release", json={"actor_id": "estimator-1"}
    )
    assert response.json()["status"] == "released"

    response = client.post(f"/projects/{project_id}/production-check")
    assert response.json()["status"] == "blocked"
    assert response.json()["plan"]["inventory_issues"][0]["shortage"] == 2


def test_agent_cannot_be_bypassed_for_approval(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    project_id = client.post("/projects/intake", json={
        "source_summary": "Estimator-approved summary for 100 room identification signs."
    }).json()["id"]
    response = client.post(
        f"/projects/{project_id}/approve", json={"actor_id": "estimator-1"}
    )
    assert response.status_code == 409


def test_local_analyzer_handles_demo_brief_without_aws_credentials() -> None:
    extraction = LocalIntakeAnalyzer().analyze(source_summary="""Project: NYU Langone – Floor 4

100 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic and painted black. White raised acrylic letters with raster Braille. Interior installation. Use VHB and silicone.""")

    assert extraction.project_name == "NYU Langone – Floor 4"
    assert extraction.specification.quantity == 100
    assert extraction.specification.width_in == 8
    assert extraction.specification.height_in == 10
    assert extraction.specification.panel_material_id == "ACRYLIC-NG-125-48X96"
    assert extraction.specification.requested_mounting == ["VHB", "silicone"]


def test_local_analyzer_accepts_explicit_tbd_paint_code() -> None:
    extraction = LocalIntakeAnalyzer().analyze(
        source_summary="100 signs",
        clarification="Paint TBD.",
    )

    assert extraction.specification.paint_code == "TBD"


def test_local_analyzer_preserves_distinct_sign_sizes() -> None:
    extraction = LocalIntakeAnalyzer().analyze(source_summary="""Project: Mixed schedule

100 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic.

20 room identification signs, 24 x 10 inches, fabricated from 1/8-inch non-glare acrylic.""")

    assert len(extraction.sign_items) == 2
    assert [item.quantity for item in extraction.sign_items] == [100, 20]
    assert [(item.width_in, item.height_in) for item in extraction.sign_items] == [(8, 10), (24, 10)]
    assert [item.line_item_id for item in extraction.sign_items] == ["S001", "S002"]


def test_ready_draft_clarification_is_saved_without_bypassing_approval(tmp_path: Path) -> None:
    service = ProjectService(
        SQLiteProjectRepository(str(tmp_path / "clarification.db")), LocalIntakeAnalyzer()
    )
    client = TestClient(create_app(service))
    response = client.post("/projects/intake", json={
        "source_summary": (
            "2 room identification signs, 8 x 10 inches, non-glare acrylic, "
            "painted black, interior on painted drywall. Use VHB and silicone."
        )
    })
    assert response.status_code == 201
    draft = response.json()
    project_id = draft["id"]
    assert draft["status"] == "ready_for_review"
    assert [field["field"] for field in draft["missing_fields"]] == ["S001.paint_code"]

    response = client.post(f"/projects/{project_id}/clarifications", json={
        "clarification": "Approved paint code is P-100."
    })
    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "ready_for_review"
    assert updated["specification"]["paint_code"] == "P-100"
    assert updated["missing_fields"] == []
    assert updated["version"] == draft["version"] + 1
    assert updated["plan"]["bom"] == draft["plan"]["bom"]
    assert [event["event"] for event in updated["audit_events"]][-2:] == [
        "clarification_received", "project_reanalyzed"
    ]
    assert client.get(f"/projects/{project_id}").json() == updated
    assert client.post(f"/projects/{project_id}/release", json={
        "actor_id": "estimator-1"
    }).status_code == 409

    approved = client.post(f"/projects/{project_id}/approve", json={
        "actor_id": "estimator-1"
    }).json()
    response = client.post(f"/projects/{project_id}/clarifications", json={
        "clarification": "Approved paint code is P-200."
    })
    assert response.status_code == 409
    assert client.get(f"/projects/{project_id}").json() == approved
