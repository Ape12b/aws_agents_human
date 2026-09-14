from __future__ import annotations

from datetime import date, datetime, timezone
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class Provenance(StrEnum):
    PROVIDED = "provided"
    CALCULATED = "calculated"
    SUGGESTED = "suggested"
    MISSING = "missing"
    HUMAN_APPROVED = "human_approved"


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    NEEDS_INFORMATION = "needs_information"
    READY_FOR_REVIEW = "ready_for_review"
    APPROVED = "approved"
    RELEASED = "released"
    IN_PRODUCTION = "in_production"
    BLOCKED = "blocked"
    COMPLETE = "complete"


class SignSpecification(BaseModel):
    line_item_id: str | None = None
    description: str | None = None
    sign_family: Literal[
        "flat_panel", "sign_box", "acrylic_letters", "thermoformed", "miscellaneous"
    ] = "flat_panel"
    quantity: int | None = Field(default=None, gt=0)
    width_in: float | None = Field(default=None, gt=0)
    height_in: float | None = Field(default=None, gt=0)
    requested_material: str | None = None
    requested_thickness_in: float | None = Field(default=None, gt=0)
    panel_material_id: str | None = None
    allow_rotation: bool = True
    custom_stock_width_in: float | None = Field(default=None, gt=0)
    custom_stock_height_in: float | None = Field(default=None, gt=0)
    custom_stock_source: str | None = None
    thickness_in: float | None = Field(default=None, gt=0)
    finish: str | None = None
    paint_color: str | None = None
    paint_code: str | None = None
    graphics_method: str | None = None
    braille_method: str | None = None
    environment: Literal["interior", "exterior"] | None = None
    mounting_surface: str | None = None
    requested_mounting: list[str] = Field(default_factory=list)
    depth_in: float | None = Field(default=None, gt=0)
    face_count: int | None = Field(default=None, gt=0)
    illuminated: bool | None = None
    lighting_system: str | None = None
    extrusion_sku: str | None = None
    extrusion_stock_length_ft: float | None = Field(default=None, gt=0)
    letter_count: int | None = Field(default=None, gt=0)
    max_letter_width_in: float | None = Field(default=None, gt=0)
    max_letter_height_in: float | None = Field(default=None, gt=0)
    custom_operations: list[str] = Field(default_factory=list)
    custom_material_summary: str | None = None


class MissingField(BaseModel):
    field: str
    question: str
    severity: Literal["required", "recommended"]
    reason: str


class ProvenanceRecord(BaseModel):
    field: str
    source: Provenance
    explanation: str


class CalculationAssumption(BaseModel):
    name: str
    value: str


class SheetPlacement(BaseModel):
    part_index: int
    sheet_id: int
    x_in: float
    y_in: float
    width_in: float
    height_in: float
    rotated: bool
    line_item_id: str | None = None
    line_item_part_number: int | None = None


class SheetCalculation(BaseModel):
    material_id: str
    stock_width_in: float
    stock_height_in: float
    part_width_in: float | None
    part_height_in: float | None
    quantity: int
    selected_orientation: Literal["as_entered", "rotated", "optimized_mixed"]
    columns: int
    rows: int
    parts_per_sheet: int
    sheets_required: int
    material_utilization_pct: float
    waste_pct: float
    assumptions: list[CalculationAssumption]
    algorithm: Literal["rectangular_grid_v1", "genetic_guillotine_v1"] = "rectangular_grid_v1"
    largest_continuous_offcut_sq_in: float | None = None
    placements: list[SheetPlacement] = Field(default_factory=list)


class LinearCalculation(BaseModel):
    sku: str
    required_length_ft: float
    stock_length_ft: float
    pieces_required: int
    purchased_length_ft: float
    waste_length_ft: float
    waste_pct: float
    assumptions: list[CalculationAssumption]


class BOMLine(BaseModel):
    sku: str
    description: str
    quantity: float = Field(gt=0)
    unit: str
    source: Provenance
    notes: list[str] = Field(default_factory=list)


class MountingOption(BaseModel):
    id: str
    name: str
    component_skus: list[str]
    rationale: str
    warnings: list[str] = Field(default_factory=list)
    requires_human_approval: bool = True


class RoutingStep(BaseModel):
    sequence: int = Field(gt=0)
    operation: str
    department: str
    source: Provenance


class InventoryIssue(BaseModel):
    sku: str
    required: float
    available: float
    unit: str
    shortage: float
    message: str


class ProductionAssessment(BaseModel):
    accepted: bool
    estimated_days: float | None = None
    expected_completion_date: date | None = None
    risk: Literal["low", "medium", "high"]
    issues: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    method: Literal["transparent_rules_v1"] = "transparent_rules_v1"


class ProductionPlan(BaseModel):
    sheet_calculation: SheetCalculation | None = None
    sheet_calculations: list[SheetCalculation] = Field(default_factory=list)
    linear_calculations: list[LinearCalculation] = Field(default_factory=list)
    bom: list[BOMLine] = Field(default_factory=list)
    mounting_options: list[MountingOption] = Field(default_factory=list)
    routing: list[RoutingStep] = Field(default_factory=list)
    inventory_issues: list[InventoryIssue] = Field(default_factory=list)
    production_assessment: ProductionAssessment | None = None


class AuditEvent(BaseModel):
    event: str
    actor_type: Literal["human", "agent", "system"]
    actor_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    details: dict[str, Any] = Field(default_factory=dict)


class Project(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    customer: str | None = None
    source_summary: str
    specification: SignSpecification
    sign_items: list[SignSpecification] = Field(default_factory=list)
    provenance: list[ProvenanceRecord] = Field(default_factory=list)
    missing_fields: list[MissingField] = Field(default_factory=list)
    plan: ProductionPlan = Field(default_factory=ProductionPlan)
    status: ProjectStatus = ProjectStatus.DRAFT
    workflow_stage: Literal["sheet", "gauged"] = "sheet"
    material_approvals: dict[str, str] = Field(default_factory=dict)
    material_conflicts: dict[str, str] = Field(default_factory=dict)
    gauging_issues: dict[str, str] = Field(default_factory=dict)
    stock_research: dict[str, list[dict[str, str]]] = Field(default_factory=dict)
    archived_at: datetime | None = None
    version: int = 1
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    audit_events: list[AuditEvent] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_specification(cls, value: Any) -> Any:
        if isinstance(value, dict) and not value.get("sign_items") and value.get("specification"):
            value["sign_items"] = [value["specification"]]
        return value

    @model_validator(mode="after")
    def validate_release_requires_approval(self) -> Project:
        if self.status in {
            ProjectStatus.RELEASED,
            ProjectStatus.IN_PRODUCTION,
            ProjectStatus.BLOCKED,
            ProjectStatus.COMPLETE,
        } and not any(event.event == "project_approved" for event in self.audit_events):
            raise ValueError("A project cannot be released without a human approval event")
        return self
