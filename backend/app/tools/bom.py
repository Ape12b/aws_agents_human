from __future__ import annotations

from math import ceil

from app.domain.models import BOMLine, MountingOption, Provenance, SheetCalculation, SignSpecification


def build_flat_panel_bom(
    *,
    specification: SignSpecification,
    sheet_calculation: SheetCalculation,
    selected_mounting: MountingOption | None = None,
) -> list[BOMLine]:
    bom = [
        BOMLine(
            sku=sheet_calculation.material_id,
            description="Panel sheet material",
            quantity=sheet_calculation.sheets_required,
            unit="sheet",
            source=Provenance.CALCULATED,
            notes=["Simple rectangular layout; remnant reuse not included."],
        )
    ]
    if selected_mounting:
        perimeter_ft = 2 * ((specification.width_in or 0) + (specification.height_in or 0)) / 12
        if "VHB-4950" in selected_mounting.component_skus:
            bom.append(
                BOMLine(
                    sku="VHB-4950",
                    description="VHB mounting tape",
                    quantity=round(perimeter_ft * (specification.quantity or 0), 1),
                    unit="ft",
                    source=Provenance.SUGGESTED,
                    notes=["Budgetary estimate; final application pattern requires approval."],
                )
            )
        if "SIL-NEUTRAL-CLEAR" in selected_mounting.component_skus:
            bom.append(
                BOMLine(
                    sku="SIL-NEUTRAL-CLEAR",
                    description="Neutral-cure clear silicone",
                    quantity=max(1, ceil((specification.quantity or 0) / 10)),
                    unit="tube",
                    source=Provenance.SUGGESTED,
                    notes=["Budgetary allowance of one tube per ten signs."],
                )
            )
    return bom

