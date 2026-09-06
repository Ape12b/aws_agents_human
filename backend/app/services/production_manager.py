from __future__ import annotations

from datetime import date
from typing import Protocol

import httpx

from app.domain.models import ProductionAssessment, Project
from app.tools.catalog import load_catalog


class ProductionManager(Protocol):
    def assess(self, project: Project) -> ProductionAssessment: ...


def _requirements(project: Project) -> list[dict]:
    inventory = load_catalog("inventory.json")
    return [
        {
            "sku": line.sku,
            "required": line.quantity,
            "available": float(inventory.get(line.sku, {}).get("available", 0)),
            "unit": line.unit,
        }
        for line in project.plan.bom
    ]


class HttpProductionManager:
    def __init__(self, base_url: str, timeout_seconds: float = 10) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def assess(self, project: Project) -> ProductionAssessment:
        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.post(
                f"{self.base_url}/v1/production/assess",
                json={
                    "project_id": project.id,
                    "operation_count": len(project.plan.routing),
                    "quantity": sum(item.quantity or 0 for item in project.sign_items),
                    "requirements": _requirements(project),
                    "shop_load_pct": {"Paint": 87, "Graphics": 64, "Assembly": 58},
                },
            )
            response.raise_for_status()
            return ProductionAssessment.model_validate(response.json())


class LocalProductionManager:
    """Deterministic test double matching the external service contract."""

    def assess(self, project: Project) -> ProductionAssessment:
        issues = project.plan.inventory_issues
        if issues:
            return ProductionAssessment(
                accepted=False,
                risk="high",
                issues=[issue.message for issue in issues],
                actions=["Create a purchasing request for the shortage."],
                method="transparent_rules_v1",
            )
        return ProductionAssessment(
            accepted=True,
            estimated_days=5.0,
            expected_completion_date=date.today(),
            risk="low",
            method="transparent_rules_v1",
        )

