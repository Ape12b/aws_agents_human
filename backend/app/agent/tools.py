from strands import tool

from app.domain.models import BOMLine, MountingOption, SheetCalculation, SignSpecification
from app.tools import (
    build_flat_panel_bom,
    calculate_linear_material,
    calculate_sheet_material,
    check_inventory,
    generate_production_route,
    lookup_mounting_options,
    validate_sign_specification,
)


@tool
def validate_specification(specification: dict) -> dict:
    """Validate a supported sign specification and return missing production inputs."""
    spec = SignSpecification.model_validate(specification)
    return {"missing_fields": [item.model_dump(mode="json") for item in validate_sign_specification(spec)]}


@tool
def calculate_stock_lengths(sku: str, required_length_ft: float, stock_length_ft: float) -> dict:
    """Convert required linear footage into whole controlled stock lengths."""
    return calculate_linear_material(
        sku=sku, required_length_ft=required_length_ft, stock_length_ft=stock_length_ft
    ).model_dump(mode="json")


@tool
def calculate_panel_sheets(
    material_id: str,
    part_width_in: float,
    part_height_in: float,
    quantity: int,
    stock_width_in: float = 48,
    stock_height_in: float = 96,
) -> dict:
    """Calculate a simple rectangular sheet layout. Never use mental arithmetic instead."""
    result = calculate_sheet_material(
        material_id=material_id,
        part_width_in=part_width_in,
        part_height_in=part_height_in,
        quantity=quantity,
        stock_width_in=stock_width_in,
        stock_height_in=stock_height_in,
    )
    return result.model_dump(mode="json")


@tool
def find_mounting_options(environment: str, mounting_surface: str) -> list[dict]:
    """Return only controlled-catalog mounting options for an environment and surface."""
    return [option.model_dump(mode="json") for option in lookup_mounting_options(
        environment=environment, mounting_surface=mounting_surface
    )]


@tool
def create_production_route(specification: dict) -> list[dict]:
    """Create a family-specific rules-based production route."""
    spec = SignSpecification.model_validate(specification)
    return [step.model_dump(mode="json") for step in generate_production_route(spec)]


@tool
def create_preliminary_bom(
    specification: dict,
    sheet_calculation: dict,
    selected_mounting: dict | None = None,
) -> list[dict]:
    """Build a preliminary BOM from deterministic calculation and controlled catalog results."""
    spec = SignSpecification.model_validate(specification)
    calculation = SheetCalculation.model_validate(sheet_calculation)
    mounting = MountingOption.model_validate(selected_mounting) if selected_mounting else None
    return [line.model_dump(mode="json") for line in build_flat_panel_bom(
        specification=spec, sheet_calculation=calculation, selected_mounting=mounting
    )]


@tool
def find_inventory_shortages(bom: list[dict]) -> list[dict]:
    """Compare a preliminary BOM with simulated inventory and return shortages."""
    lines = [BOMLine.model_validate(line) for line in bom]
    return [issue.model_dump(mode="json") for issue in check_inventory(lines)]


AGENT_TOOLS = [
    validate_specification,
    calculate_panel_sheets,
    calculate_stock_lengths,
    find_mounting_options,
    create_production_route,
    create_preliminary_bom,
    find_inventory_shortages,
]
