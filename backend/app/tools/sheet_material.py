from __future__ import annotations

from app.domain.models import CalculationAssumption, SheetCalculation, SheetPlacement
from app.tools.genetic_nesting import Part, run_optimizer


def calculate_mixed_sheet_material(
    *,
    material_id: str,
    part_batches: list[tuple[str, float, float, int, bool]],
    stock_width_in: float = 48,
    stock_height_in: float = 96,
    edge_margin_in: float = 0.25,
    kerf_in: float = 0.125,
) -> SheetCalculation:
    if not part_batches:
        raise ValueError("At least one part batch is required")
    if stock_width_in <= 0 or stock_height_in <= 0:
        raise ValueError("Stock dimensions must be positive")
    if edge_margin_in < 0 or kerf_in < 0:
        raise ValueError("Edge margin and kerf cannot be negative")

    usable_width = stock_width_in - (2 * edge_margin_in)
    usable_height = stock_height_in - (2 * edge_margin_in)
    if usable_width <= 0 or usable_height <= 0:
        raise ValueError("Edge margins consume the entire stock sheet")

    parts: list[Part] = []
    metadata: list[tuple[str, int]] = []
    total_area = 0.0
    for line_item_id, width, height, quantity, allow_rotation in part_batches:
        if width <= 0 or height <= 0 or quantity <= 0:
            raise ValueError("Part dimensions and quantities must be positive")
        if not ((width <= usable_width and height <= usable_height) or
                (allow_rotation and height <= usable_width and width <= usable_height)):
            raise ValueError(f"Item {line_item_id}: {width:g} x {height:g} in does not fit {stock_width_in:g} x {stock_height_in:g} in stock (usable {usable_width:g} x {usable_height:g} in; rotation {'allowed' if allow_rotation else 'disabled'})")
        for part_number in range(1, quantity + 1):
            parts.append(Part(width, height, allow_rotation))
            metadata.append((line_item_id, part_number))
        total_area += width * height * quantity

    sheets_required, optimized_placements, largest_offcut = run_optimizer(
        parts,
        sheet_width=usable_width,
        sheet_height=usable_height,
        kerf=kerf_in,
    )
    counts_by_sheet = [
        sum(placement.sheet_id == sheet_id for placement in optimized_placements)
        for sheet_id in range(sheets_required)
    ]
    placements: list[SheetPlacement] = []
    for placement in optimized_placements:
        line_item_id, part_number = metadata[placement.part_index]
        placements.append(SheetPlacement(
            part_index=placement.part_index,
            sheet_id=placement.sheet_id,
            x_in=round(placement.x + edge_margin_in, 4),
            y_in=round(placement.y + edge_margin_in, 4),
            width_in=placement.width,
            height_in=placement.height,
            rotated=placement.rotated,
            line_item_id=line_item_id,
            line_item_part_number=part_number,
        ))

    purchased_area = stock_width_in * stock_height_in * sheets_required
    utilization = round((total_area / purchased_area) * 100, 2)
    distinct_sizes = {(width, height) for _, width, height, _, _ in part_batches}
    only_batch = part_batches[0] if len(distinct_sizes) == 1 else None
    return SheetCalculation(
        material_id=material_id,
        stock_width_in=stock_width_in,
        stock_height_in=stock_height_in,
        part_width_in=only_batch[1] if only_batch else None,
        part_height_in=only_batch[2] if only_batch else None,
        quantity=len(parts),
        selected_orientation="optimized_mixed",
        columns=0,
        rows=0,
        parts_per_sheet=max(counts_by_sheet),
        sheets_required=sheets_required,
        material_utilization_pct=utilization,
        waste_pct=round(100 - utilization, 2),
        algorithm="genetic_guillotine_v1",
        largest_continuous_offcut_sq_in=round(largest_offcut, 2),
        placements=placements,
        assumptions=[
            CalculationAssumption(name="layout", value="multi-item genetic best-fit guillotine nesting"),
            CalculationAssumption(name="population_size", value="40"),
            CalculationAssumption(name="generations", value="60"),
            CalculationAssumption(name="random_seed", value="42"),
            CalculationAssumption(name="edge_margin_in", value=str(edge_margin_in)),
            CalculationAssumption(name="kerf_in", value=str(kerf_in)),
            CalculationAssumption(name="remnant_reuse", value="not included"),
        ],
    )


def calculate_sheet_material(
    *,
    material_id: str,
    part_width_in: float,
    part_height_in: float,
    quantity: int,
    stock_width_in: float = 48,
    stock_height_in: float = 96,
    edge_margin_in: float = 0.25,
    kerf_in: float = 0.125,
) -> SheetCalculation:
    return calculate_mixed_sheet_material(
        material_id=material_id,
        part_batches=[("S001", part_width_in, part_height_in, quantity, True)],
        stock_width_in=stock_width_in,
        stock_height_in=stock_height_in,
        edge_margin_in=edge_margin_in,
        kerf_in=kerf_in,
    )
