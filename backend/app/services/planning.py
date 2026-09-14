from collections import defaultdict
from math import ceil

from app.agent.schemas import IntakeExtraction
from app.domain.models import (
    BOMLine,
    MissingField,
    ProductionPlan,
    ProjectStatus,
    Provenance,
    RoutingStep,
    SignSpecification,
)
from app.tools import (
    calculate_linear_material,
    calculate_mixed_sheet_material,
    check_inventory,
    generate_production_route,
    lookup_mounting_options,
    validate_sign_specification,
)
from app.tools.catalog import load_catalog


class PlanningError(ValueError):
    pass


def _find_material(material_id: str) -> dict:
    for material in load_catalog("materials.json"):
        if material["id"] == material_id:
            return material
    raise PlanningError(f"Unknown controlled material SKU: {material_id}")


def _find_linear_material(material_id: str) -> dict:
    for material in load_catalog("linear_materials.json"):
        if material["id"] == material_id:
            return material
    raise PlanningError(f"Unknown controlled linear material SKU: {material_id}")


def _scoped_missing(items: list[SignSpecification]) -> list[MissingField]:
    missing: list[MissingField] = []
    for index, item in enumerate(items):
        item.line_item_id = item.line_item_id or f"S{index + 1:03d}"
        item.description = item.description or f"Sign item {index + 1}"
        for field in validate_sign_specification(item):
            missing.append(MissingField(
                field=f"{item.line_item_id}.{field.field}",
                question=f"{item.line_item_id} — {field.question}",
                severity=field.severity,
                reason=field.reason,
            ))
    return missing


def _part_batch(item: SignSpecification) -> tuple[str, float, float, int, bool]:
    assert item.line_item_id and item.width_in and item.height_in and item.quantity
    width = item.width_in
    height = item.height_in
    quantity = item.quantity
    if item.sign_family == "sign_box":
        assert item.face_count
        quantity *= item.face_count
    elif item.sign_family == "acrylic_letters":
        assert item.letter_count and item.max_letter_width_in and item.max_letter_height_in
        width = item.max_letter_width_in
        height = item.max_letter_height_in
        quantity = item.letter_count
    return item.line_item_id, width, height, quantity, item.allow_rotation


def build_canonical_plan(extraction: IntakeExtraction, panel_plan: ProductionPlan | None = None) -> tuple[ProjectStatus, list[MissingField], ProductionPlan]:
    """Build one auditable plan from every extracted sign line item."""
    items = extraction.sign_items
    missing = _scoped_missing(items)
    if any(field.severity == "required" for field in missing):
        return ProjectStatus.NEEDS_INFORMATION, missing, ProductionPlan()

    material_groups: dict[str, list[SignSpecification]] = defaultdict(list)
    mounting_options = []
    routing: list[RoutingStep] = []
    seen_operations: set[str] = set()
    linear_calculations = []
    tape_length_ft = 0.0
    silicone_sign_count = 0

    for item in items:
        for step in generate_production_route(item):
            if step.operation not in seen_operations:
                seen_operations.add(step.operation)
                routing.append(RoutingStep(
                    sequence=len(routing) + 1,
                    operation=step.operation,
                    department=step.department,
                    source=step.source,
                ))
        if item.sign_family == "miscellaneous":
            continue

        assert item.panel_material_id and item.environment and item.mounting_surface
        material = _find_material(item.panel_material_id)
        if item.thickness_in != material["thickness_in"]:
            raise PlanningError(
                f"{item.line_item_id}: specified thickness does not match the controlled material catalog record"
            )
        material_groups[item.panel_material_id].append(item)

        options = lookup_mounting_options(
            environment=item.environment,
            mounting_surface=item.mounting_surface,
        )
        if options:
            selected = options[0]
            if all(option.id != selected.id for option in mounting_options):
                mounting_options.append(selected)
            perimeter_ft = 2 * ((item.width_in or 0) + (item.height_in or 0)) / 12
            if "VHB-4950" in selected.component_skus:
                tape_length_ft += perimeter_ft * (item.quantity or 0)
            if "SIL-NEUTRAL-CLEAR" in selected.component_skus:
                silicone_sign_count += item.quantity or 0

        if item.sign_family == "sign_box":
            assert item.extrusion_sku and item.width_in and item.height_in and item.quantity
            linear_material = _find_linear_material(item.extrusion_sku)
            perimeter_ft = 2 * (item.width_in + item.height_in) / 12
            linear_calculations.append(calculate_linear_material(
                sku=linear_material["id"],
                required_length_ft=perimeter_ft * item.quantity,
                stock_length_ft=linear_material["stock_length_ft"],
            ))

    sheet_calculations = list(panel_plan.sheet_calculations) if panel_plan else []
    bom: list[BOMLine] = list(panel_plan.bom) if panel_plan else []
    for material_id, grouped_items in ([] if panel_plan else material_groups.items()):
        material = _find_material(material_id)
        try:
            calculation = calculate_mixed_sheet_material(
                material_id=material_id,
                part_batches=[_part_batch(item) for item in grouped_items],
                stock_width_in=material["stock_width_in"],
                stock_height_in=material["stock_height_in"],
            )
        except ValueError as error:
            item_ids = ", ".join(item.line_item_id or "unknown" for item in grouped_items)
            raise PlanningError(
                f"Sheet layout for {item_ids} ({material_id}): {error}. "
                "Confirm the finished dimensions and approved stock sheet size."
            ) from error
        sheet_calculations.append(calculation)
        bom.append(BOMLine(
            sku=material_id,
            description=material["description"],
            quantity=calculation.sheets_required,
            unit=material["unit"],
            source=Provenance.CALCULATED,
            notes=["GA guillotine layout across compatible sign items; remnant reuse excluded."],
        ))

    if tape_length_ft > 0:
        bom.append(BOMLine(
            sku="VHB-4950",
            description="VHB mounting tape",
            quantity=round(tape_length_ft, 1),
            unit="ft",
            source=Provenance.SUGGESTED,
            notes=["Budgetary estimate; final application pattern requires approval."],
        ))
    if silicone_sign_count > 0:
        bom.append(BOMLine(
            sku="SIL-NEUTRAL-CLEAR",
            description="Neutral-cure clear silicone",
            quantity=max(1, ceil(silicone_sign_count / 10)),
            unit="tube",
            source=Provenance.SUGGESTED,
            notes=["Budgetary allowance of one tube per ten signs."],
        ))
    for linear in linear_calculations:
        material = _find_linear_material(linear.sku)
        bom.append(BOMLine(
            sku=linear.sku,
            description=material["description"],
            quantity=linear.pieces_required,
            unit=material["unit"],
            source=Provenance.CALCULATED,
            notes=["Perimeter allowance only; remnant reuse and cut loss are excluded."],
        ))

    plan = ProductionPlan(
        sheet_calculation=sheet_calculations[0] if sheet_calculations else None,
        sheet_calculations=sheet_calculations,
        linear_calculations=linear_calculations,
        bom=bom,
        mounting_options=mounting_options,
        routing=routing,
        inventory_issues=check_inventory(bom),
    )
    return ProjectStatus.READY_FOR_REVIEW, missing, plan
