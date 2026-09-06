from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_material_shortage_blocks_release() -> None:
    response = client.post("/v1/production/assess", json={
        "project_id": "1042",
        "operation_count": 10,
        "quantity": 100,
        "requirements": [
            {"sku": "ACRYLIC-NG-125-48X96", "required": 3, "available": 1, "unit": "sheet"}
        ],
        "shop_load_pct": {"Paint": 87},
    })
    assert response.status_code == 200
    result = response.json()
    assert result["accepted"] is False
    assert result["risk"] == "high"
    assert "requires 3 sheet" in result["issues"][0]


def test_available_material_returns_transparent_estimate() -> None:
    result = client.post("/v1/production/assess", json={
        "project_id": "1043",
        "operation_count": 8,
        "quantity": 24,
        "requirements": [
            {"sku": "ACRYLIC-CLEAR-125-48X96", "required": 1, "available": 5, "unit": "sheet"}
        ],
        "shop_load_pct": {"Paint": 60},
    }).json()
    assert result["accepted"] is True
    assert result["estimated_days"] > 0
    assert result["method"] == "transparent_rules_v1"

