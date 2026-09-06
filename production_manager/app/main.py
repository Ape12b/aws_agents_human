from datetime import date, timedelta
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field


class BOMRequirement(BaseModel):
    sku: str
    required: float = Field(gt=0)
    available: float = Field(ge=0)
    unit: str


class ProductionRequest(BaseModel):
    project_id: str
    operation_count: int = Field(gt=0)
    quantity: int = Field(gt=0)
    requirements: list[BOMRequirement]
    shop_load_pct: dict[str, float] = Field(default_factory=dict)


class ProductionResponse(BaseModel):
    accepted: bool
    estimated_days: float | None
    expected_completion_date: date | None
    risk: Literal["low", "medium", "high"]
    issues: list[str]
    actions: list[str]
    method: Literal["transparent_rules_v1"] = "transparent_rules_v1"


def assess_production(request: ProductionRequest) -> ProductionResponse:
    shortages = [item for item in request.requirements if item.available < item.required]
    overloaded = [
        (department, load) for department, load in request.shop_load_pct.items() if load >= 85
    ]
    issues = [
        f"{item.sku}: requires {item.required:g} {item.unit}; {item.available:g} available."
        for item in shortages
    ]
    issues.extend(f"{department} is at {load:g}% capacity." for department, load in overloaded)

    if shortages:
        return ProductionResponse(
            accepted=False,
            estimated_days=None,
            expected_completion_date=None,
            risk="high",
            issues=issues,
            actions=[
                "Create a purchasing request for the shortage.",
                "Select an estimator-approved alternate material.",
                "Split the release after material availability is confirmed.",
            ],
        )

    base_days = 1.5 + request.operation_count * 0.35 + request.quantity * 0.018
    load_factor = 1 + (max(request.shop_load_pct.values(), default=50) / 250)
    estimated_days = round(base_days * load_factor, 1)
    risk = "medium" if overloaded or estimated_days >= 7 else "low"
    return ProductionResponse(
        accepted=True,
        estimated_days=estimated_days,
        expected_completion_date=date.today() + timedelta(days=max(1, round(estimated_days))),
        risk=risk,
        issues=issues,
        actions=["Monitor the identified capacity constraint."] if issues else [],
    )


app = FastAPI(title="Production Manager API", version="1.0.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "production-manager"}


@app.post("/v1/production/assess", response_model=ProductionResponse)
def production_assessment(request: ProductionRequest) -> ProductionResponse:
    return assess_production(request)

