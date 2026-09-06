from __future__ import annotations

from app.domain.models import Provenance, RoutingStep, SignSpecification


def generate_production_route(specification: SignSpecification) -> list[RoutingStep]:
    operations: list[tuple[str, str]] = [
        ("engineering_review", "Engineering"),
        ("material_issue", "Materials"),
    ]
    family_operations = {
        "flat_panel": [("cut_panel", "Fabrication"), ("edge_finish", "Fabrication")],
        "sign_box": [
            ("cut_faces", "Fabrication"),
            ("fabricate_returns", "Fabrication"),
            ("assemble_sign_box", "Assembly"),
        ],
        "acrylic_letters": [
            ("program_letters", "Engineering"),
            ("cut_letters", "Fabrication"),
            ("edge_finish", "Fabrication"),
        ],
        "thermoformed": [
            ("machine_forming_tool", "Fabrication"),
            ("heat_form", "Thermoforming"),
            ("trim_form", "Fabrication"),
        ],
    }
    if specification.sign_family == "miscellaneous":
        operations.extend([
            (operation.strip().lower().replace(" ", "_"), "Custom fabrication")
            for operation in specification.custom_operations
        ])
    else:
        operations.extend(family_operations[specification.sign_family])
    if specification.sign_family == "sign_box" and specification.illuminated:
        operations.append(("install_lighting", "Electrical"))
    if specification.finish and "paint" in specification.finish.lower():
        operations.append(("paint", "Paint"))
    if specification.graphics_method:
        operations.append(("fabricate_graphics", "Graphics"))
    if specification.braille_method:
        operations.append(("install_braille", "Graphics"))
    operations.extend(
        [
            ("assembly", "Assembly"),
            ("quality_control", "Quality"),
            ("packaging", "Shipping"),
        ]
    )
    return [
        RoutingStep(
            sequence=index,
            operation=operation,
            department=department,
            source=Provenance.CALCULATED,
        )
        for index, (operation, department) in enumerate(operations, start=1)
    ]


def generate_flat_panel_route(specification: SignSpecification) -> list[RoutingStep]:
    return generate_production_route(specification)
