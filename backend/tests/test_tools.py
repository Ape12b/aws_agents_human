import pytest

from app.domain.models import SignSpecification
from app.tools import (
    build_flat_panel_bom,
    calculate_linear_material,
    calculate_sheet_material,
    check_inventory,
    generate_flat_panel_route,
    generate_production_route,
    lookup_mounting_options,
    validate_flat_panel_specification,
)


def complete_specification() -> SignSpecification:
    return SignSpecification(
        quantity=100,
        width_in=8,
        height_in=10,
        panel_material_id="ACRYLIC-NG-125-48X96",
        thickness_in=0.125,
        finish="painted",
        paint_color="black",
        graphics_method="raised acrylic letters",
        braille_method="raster",
        environment="interior",
        mounting_surface="painted drywall",
        requested_mounting=["VHB", "silicone"],
    )


def test_validation_keeps_paint_code_as_review_item() -> None:
    missing = validate_flat_panel_specification(complete_specification())
    assert [item.field for item in missing] == ["paint_code"]
    assert missing[0].severity == "recommended"


def test_sheet_calculation_uses_genetic_mixed_orientation_layout() -> None:
    calculation = calculate_sheet_material(
        material_id="ACRYLIC-NG-125-48X96",
        part_width_in=8,
        part_height_in=10,
        quantity=100,
    )
    assert calculation.parts_per_sheet == 47
    assert calculation.sheets_required == 3
    assert calculation.selected_orientation == "optimized_mixed"
    assert calculation.algorithm == "genetic_guillotine_v1"
    assert len(calculation.placements) == 100

    for placement in calculation.placements:
        assert placement.x_in >= 0.25
        assert placement.y_in >= 0.25
        assert placement.x_in + placement.width_in <= 47.75
        assert placement.y_in + placement.height_in <= 95.75

    for index, first in enumerate(calculation.placements):
        for second in calculation.placements[index + 1:]:
            if first.sheet_id != second.sheet_id:
                continue
            separated = (
                first.x_in + first.width_in <= second.x_in
                or second.x_in + second.width_in <= first.x_in
                or first.y_in + first.height_in <= second.y_in
                or second.y_in + second.height_in <= first.y_in
            )
            assert separated


def test_sheet_calculation_rejects_oversized_part() -> None:
    with pytest.raises(ValueError, match="does not fit"):
        calculate_sheet_material(
            material_id="TEST",
            part_width_in=60,
            part_height_in=100,
            quantity=1,
        )


def test_linear_material_rounds_up_to_whole_stock_lengths() -> None:
    calculation = calculate_linear_material(
        sku="EXTRUSION-2IN", required_length_ft=37, stock_length_ft=20
    )
    assert calculation.pieces_required == 2
    assert calculation.purchased_length_ft == 40
    assert calculation.waste_length_ft == 3


def test_miscellaneous_route_preserves_human_operations() -> None:
    specification = SignSpecification(
        sign_family="miscellaneous",
        custom_operations=["Waterjet", "TIG Weld", "Grind"],
    )
    operations = [step.operation for step in generate_production_route(specification)]
    assert operations[2:5] == ["waterjet", "tig_weld", "grind"]


def test_mounting_bom_route_and_shortage() -> None:
    specification = complete_specification()
    calculation = calculate_sheet_material(
        material_id=specification.panel_material_id or "",
        part_width_in=specification.width_in or 0,
        part_height_in=specification.height_in or 0,
        quantity=specification.quantity or 0,
    )
    mounting = lookup_mounting_options(
        environment=specification.environment or "",
        mounting_surface=specification.mounting_surface or "",
    )
    assert len(mounting) == 1
    assert mounting[0].requires_human_approval

    bom = build_flat_panel_bom(
        specification=specification,
        sheet_calculation=calculation,
        selected_mounting=mounting[0],
    )
    issues = check_inventory(bom)
    assert issues[0].sku == "ACRYLIC-NG-125-48X96"
    assert issues[0].shortage == 2

    route = generate_flat_panel_route(specification)
    assert "paint" in [step.operation for step in route]
    assert "install_braille" in [step.operation for step in route]
