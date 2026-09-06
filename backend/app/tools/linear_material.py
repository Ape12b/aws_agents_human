from math import ceil

from app.domain.models import CalculationAssumption, LinearCalculation


def calculate_linear_material(
    *, sku: str, required_length_ft: float, stock_length_ft: float
) -> LinearCalculation:
    """Convert a required length into whole purchasable stock lengths."""
    if required_length_ft <= 0 or stock_length_ft <= 0:
        raise ValueError("Required and stock lengths must be positive")
    pieces = ceil(required_length_ft / stock_length_ft)
    purchased = pieces * stock_length_ft
    waste = purchased - required_length_ft
    return LinearCalculation(
        sku=sku,
        required_length_ft=round(required_length_ft, 3),
        stock_length_ft=stock_length_ft,
        pieces_required=pieces,
        purchased_length_ft=round(purchased, 3),
        waste_length_ft=round(waste, 3),
        waste_pct=round((waste / purchased) * 100, 2),
        assumptions=[
            CalculationAssumption(
                name="stock_usage",
                value="Whole stock lengths; remnant reuse and cut loss are not modeled.",
            )
        ],
    )
