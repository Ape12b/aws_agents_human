from __future__ import annotations

from app.domain.models import MissingField, SignSpecification
from app.tools.catalog import load_catalog


COMMON_REQUIRED_FIELDS: dict[str, tuple[str, str]] = {
    "quantity": ("How many signs are required?", "Quantity is required for all material calculations."),
    "width_in": ("What is the finished sign width in inches?", "Width is required for sheet layout."),
    "height_in": ("What is the finished sign height in inches?", "Height is required for sheet layout."),
    "panel_material_id": (
        "Which approved panel material and stock item should be used?",
        "A controlled material SKU is required before calculating a BOM.",
    ),
    "thickness_in": ("What panel thickness is required?", "Thickness must match the approved material."),
    "finish": ("What finish is required?", "The finish determines production operations."),
    "environment": ("Is the installation interior or exterior?", "Environment affects mounting eligibility."),
    "mounting_surface": (
        "What surface will the signs be mounted to?",
        "The mounting surface is needed before presenting mounting options.",
    ),
}

FAMILY_REQUIRED_FIELDS: dict[str, dict[str, tuple[str, str]]] = {
    "sign_box": {
        "depth_in": ("What is the finished sign-box depth?", "Depth controls return fabrication."),
        "face_count": ("How many faces does each sign box require?", "Face count controls sheet quantity."),
        "extrusion_sku": ("Which controlled extrusion stock should be used?", "A controlled linear stock SKU is required for the frame allowance."),
    },
    "acrylic_letters": {
        "letter_count": ("How many individual letters are required in total?", "Letter count controls material quantity."),
        "max_letter_width_in": ("What maximum letter width should be used for the material envelope?", "An approved envelope is required for the preliminary sheet allowance."),
        "max_letter_height_in": ("What maximum letter height should be used for the material envelope?", "An approved envelope is required for the preliminary sheet allowance."),
    },
    "thermoformed": {
        "depth_in": ("What formed depth is required?", "Formed depth controls mold and forming operations."),
    },
}


def validate_sign_specification(specification: SignSpecification) -> list[MissingField]:
    missing: list[MissingField] = []
    if specification.sign_family == "miscellaneous":
        if not specification.custom_operations:
            missing.append(MissingField(
                field="custom_operations",
                question="What approved sequence of fabrication operations should the shop follow?",
                severity="required",
                reason="Miscellaneous work requires a human-described production route.",
            ))
        if not specification.custom_material_summary:
            missing.append(MissingField(
                field="custom_material_summary",
                question="What materials should be reserved for this custom work?",
                severity="recommended",
                reason="Custom materials remain a human-reviewed allowance in this version.",
            ))
        return missing

    for field_name, (question, reason) in COMMON_REQUIRED_FIELDS.items():
        if getattr(specification, field_name) in (None, "", []):
            missing.append(
                MissingField(field=field_name, question=question, severity="required", reason=reason)
            )

    for field_name, (question, reason) in FAMILY_REQUIRED_FIELDS.get(
        specification.sign_family, {}
    ).items():
        if getattr(specification, field_name) in (None, "", []):
            missing.append(
                MissingField(field=field_name, question=question, severity="required", reason=reason)
            )

    for field_name, catalog_name in (
        ("panel_material_id", "materials.json"),
        ("extrusion_sku", "linear_materials.json"),
    ):
        if field_name == "extrusion_sku" and specification.sign_family != "sign_box":
            continue
        sku = getattr(specification, field_name)
        if not sku:
            continue
        catalog = load_catalog(catalog_name)
        material = next((item for item in catalog if item["id"] == sku), None)
        if material is None:
            missing.append(MissingField(
                field=field_name,
                question=(f"Material '{sku}' is not in the controlled catalog. Confirm an "
                          "approved catalog SKU, or have the required stock added to the catalog."),
                severity="required",
                reason="No material substitution or stock calculation is allowed without a matching catalog entry.",
            ))
        elif field_name == "panel_material_id" and specification.thickness_in is not None:
            if specification.thickness_in != material["thickness_in"]:
                missing.append(MissingField(
                    field="thickness_in",
                    question=(f"The specified thickness does not match '{sku}' "
                              f"({material['thickness_in']} inches). Confirm the thickness or approved stock SKU."),
                    severity="required",
                    reason="The requested thickness must match the selected stock before planning.",
                ))

    if specification.sign_family == "sign_box" and specification.illuminated and not specification.lighting_system:
        missing.append(MissingField(
            field="lighting_system",
            question="What approved lighting system should be used?",
            severity="required",
            reason="Illuminated signs require an explicit controlled lighting system.",
        ))

    if specification.finish and "paint" in specification.finish.lower() and not specification.paint_code:
        missing.append(
            MissingField(
                field="paint_code",
                question="What approved paint code should be used, or should it be marked TBD?",
                severity="recommended",
                reason="A color name alone is not sufficient for production color matching.",
            )
        )
    return missing


def validate_flat_panel_specification(specification: SignSpecification) -> list[MissingField]:
    return validate_sign_specification(specification)
