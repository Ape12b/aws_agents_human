from __future__ import annotations

from app.domain.models import BOMLine, InventoryIssue
from app.tools.catalog import load_catalog


def check_inventory(bom: list[BOMLine]) -> list[InventoryIssue]:
    inventory = load_catalog("inventory.json")
    issues: list[InventoryIssue] = []
    for line in bom:
        item = inventory.get(line.sku)
        available = float(item["available"]) if item else 0.0
        if available < line.quantity:
            shortage = round(line.quantity - available, 2)
            issues.append(
                InventoryIssue(
                    sku=line.sku,
                    required=line.quantity,
                    available=available,
                    unit=line.unit,
                    shortage=shortage,
                    message=f"{line.sku} is short by {shortage:g} {line.unit}.",
                )
            )
    return issues

