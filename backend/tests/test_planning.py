from app.agent.schemas import IntakeExtraction
from app.domain.models import Provenance, ProvenanceRecord, ProjectStatus, SignSpecification
from app.services.planning import build_canonical_plan


def extraction_with(**overrides) -> IntakeExtraction:
    values = {
        "quantity": 100,
        "width_in": 8,
        "height_in": 10,
        "panel_material_id": "ACRYLIC-NG-125-48X96",
        "thickness_in": 0.125,
        "finish": "painted",
        "paint_color": "black",
        "graphics_method": "raised acrylic letters",
        "braille_method": "raster",
        "environment": "interior",
        "mounting_surface": "painted drywall",
        "requested_mounting": ["VHB", "silicone"],
    }
    values.update(overrides)
    return IntakeExtraction(
        project_name="NYU Floor 4",
        customer="NYU Langone",
        specification=SignSpecification(**values),
        provenance=[ProvenanceRecord(
            field="quantity", source=Provenance.PROVIDED, explanation="Explicit in brief"
        )],
        summary="Interior room identification sign package.",
    )


def test_incomplete_extraction_requests_clarification() -> None:
    status, missing, plan = build_canonical_plan(extraction_with(mounting_surface=None))
    assert status == ProjectStatus.NEEDS_INFORMATION
    assert "S001.mounting_surface" in [item.field for item in missing]
    assert plan.bom == []


def test_complete_extraction_builds_canonical_plan() -> None:
    status, missing, plan = build_canonical_plan(extraction_with())
    assert status == ProjectStatus.READY_FOR_REVIEW
    assert [item.field for item in missing] == ["S001.paint_code"]
    assert plan.sheet_calculation is not None
    assert plan.sheet_calculation.sheets_required == 3
    assert len(plan.routing) == 10
    assert plan.inventory_issues[0].shortage == 2


def test_multiple_sign_items_share_a_mixed_sheet_layout() -> None:
    first = extraction_with(quantity=100, width_in=8, height_in=10).specification
    second = SignSpecification(
        line_item_id="S002",
        description="Large room identification sign",
        quantity=20,
        width_in=24,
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
    extraction = extraction_with()
    extraction.sign_items = [first, second]

    status, _, plan = build_canonical_plan(extraction)

    assert status == ProjectStatus.READY_FOR_REVIEW
    assert len(plan.sheet_calculations) == 1
    calculation = plan.sheet_calculations[0]
    assert calculation.quantity == 120
    assert len(calculation.placements) == 120
    assert {placement.line_item_id for placement in calculation.placements} == {"S001", "S002"}


def test_sign_box_plan_includes_faces_linear_stock_and_electrical_route() -> None:
    status, missing, plan = build_canonical_plan(extraction_with(
        sign_family="sign_box",
        quantity=2,
        width_in=24,
        height_in=36,
        depth_in=6,
        face_count=2,
        illuminated=True,
        lighting_system="approved 12V LED modules",
        extrusion_sku="EXTRUSION-AL-2IN-20FT",
        paint_code="PMS Black C",
    ))
    assert status == ProjectStatus.READY_FOR_REVIEW
    assert missing == []
    assert plan.sheet_calculation is not None
    assert plan.sheet_calculation.quantity == 4
    assert plan.linear_calculations[0].pieces_required == 1
    assert "install_lighting" in [step.operation for step in plan.routing]


def test_miscellaneous_plan_requires_human_route_but_not_fake_material_math() -> None:
    status, missing, plan = build_canonical_plan(extraction_with(
        sign_family="miscellaneous",
        custom_operations=["Waterjet", "Brake", "TIG Weld", "Grind"],
        custom_material_summary=None,
    ))
    assert status == ProjectStatus.READY_FOR_REVIEW
    assert [item.field for item in missing] == ["S001.custom_material_summary"]
    assert plan.sheet_calculation is None
    assert plan.bom == []
    assert "tig_weld" in [step.operation for step in plan.routing]


def test_unknown_panel_sku_requests_information_instead_of_raising() -> None:
    extraction = extraction_with(panel_material_id="non-glare-acrylic-1/8-inch")
    status, missing, plan = build_canonical_plan(extraction)
    assert status == ProjectStatus.NEEDS_INFORMATION
    assert any(f.field == "S001.panel_material_id" and f.severity == "required" for f in missing)
    assert plan.bom == []
    assert extraction.sign_items[0].panel_material_id == "non-glare-acrylic-1/8-inch"


def test_unsupported_second_material_blocks_the_entire_plan() -> None:
    extraction = extraction_with()
    aluminum = extraction_with(quantity=200, width_in=60, panel_material_id="aluminum-1/8-inch").specification
    extraction.sign_items.append(aluminum)
    status, missing, plan = build_canonical_plan(extraction)
    assert status == ProjectStatus.NEEDS_INFORMATION
    assert any(f.field == "S002.panel_material_id" for f in missing)
    assert [i.quantity for i in extraction.sign_items] == [100, 200]
    assert plan.bom == []


def test_stock_thickness_conflict_requests_clarification() -> None:
    status, missing, plan = build_canonical_plan(extraction_with(thickness_in=0.25))
    assert status == ProjectStatus.NEEDS_INFORMATION
    assert any(f.field == "S001.thickness_in" for f in missing)
    assert plan.bom == []


def test_unknown_extrusion_requests_clarification() -> None:
    status, missing, plan = build_canonical_plan(extraction_with(
        sign_family="sign_box", depth_in=6, face_count=2, extrusion_sku="invented-extrusion"
    ))
    assert status == ProjectStatus.NEEDS_INFORMATION
    assert any(f.field == "S001.extrusion_sku" for f in missing)
    assert plan.bom == []


def test_oversized_sheet_layout_returns_actionable_planning_error():
    import pytest
    from app.services.planning import PlanningError
    with pytest.raises(PlanningError, match="Confirm the finished dimensions"):
        build_canonical_plan(extraction_with(width_in=120, height_in=120))
