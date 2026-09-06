from __future__ import annotations

from app.domain.models import MountingOption
from app.tools.catalog import load_catalog


def lookup_mounting_options(*, environment: str, mounting_surface: str) -> list[MountingOption]:
    normalized_surface = mounting_surface.strip().lower()
    matches: list[MountingOption] = []
    for option in load_catalog("mounting.json"):
        surfaces = {surface.lower() for surface in option["allowed_surfaces"]}
        if environment.lower() in option["allowed_environments"] and normalized_surface in surfaces:
            matches.append(
                MountingOption(
                    id=option["id"],
                    name=option["name"],
                    component_skus=option["component_skus"],
                    rationale=option["rationale"],
                    warnings=option["warnings"],
                    requires_human_approval=option["requires_human_approval"],
                )
            )
    return matches

