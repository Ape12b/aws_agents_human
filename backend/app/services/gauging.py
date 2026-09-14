"""Editable schedules and deterministic stock selection, independent of production readiness."""
import re
from collections import defaultdict
from app.domain.models import ProductionPlan, BOMLine, Provenance, SignSpecification
from app.tools.catalog import load_catalog
from app.tools.sheet_material import calculate_mixed_sheet_material

STANDARD_SIZES = ((48, 96), (60, 120))
EDGE_MARGIN = 0.25


def materials():
    return {m["id"]: m for m in load_catalog("materials.json")}


def fits(item, width, height):
    w, h = item.width_in, item.height_in
    if not w or not h:
        return False
    width -= 2 * EDGE_MARGIN
    height -= 2 * EDGE_MARGIN
    return (w <= width and h <= height) or (item.allow_rotation and h <= width and w <= height)


def normalize_rows(items):
    seen = set()
    for index, item in enumerate(items):
        item.line_item_id = item.line_item_id or f"S{index+1:03d}"
        if item.line_item_id in seen:
            raise ValueError("Each row needs a unique item ID")
        seen.add(item.line_item_id)
        description = item.description or "Sign item"
        # Compatibility with older drafts that used the entire paragraph as a title.
        if not item.requested_material:
            for name in ("non-glare acrylic", "clear acrylic", "aluminum composite", "aluminum", "stainless steel", "polycarbonate", "expanded PVC"):
                if name.lower() in description.lower():
                    item.requested_material = name
                    break
        match = re.match(r"(?:[\d,]+\s+)?([^,.\n]*?signs?)\b", description, re.I)
        if match:
            item.description = match.group(1).strip()
        else:
            item.description = description.split(",")[0].split("\n")[0][:100]
    return items


def material_signature(item):
    return f"{item.panel_material_id}|{item.thickness_in}|{item.requested_material}"


def conflicts(items, approvals):
    result = {}
    catalog = materials()
    for item in items:
        selected = catalog.get(item.panel_material_id)
        if not selected:
            continue
        requested = (item.requested_material or "").strip().lower()
        actual = selected["material"].lower()
        mismatch = requested and requested != actual
        requested_thickness = item.requested_thickness_in if item.requested_thickness_in is not None else item.thickness_in
        thickness = (requested_thickness is not None and requested_thickness != selected["thickness_in"]) or (item.thickness_in is not None and item.thickness_in != selected["thickness_in"])
        if (mismatch or thickness) and approvals.get(item.line_item_id) != material_signature(item):
            result[item.line_item_id] = f"Requested {item.requested_material or 'material'} at {requested_thickness or 'unspecified'} in; selected {selected['description']}. Approve this specific change before gauging."
    return result


def gauge(items, material_conflicts):
    catalog = materials()
    issues, oversized = {}, []
    groups = defaultdict(list)
    for original in items:
        item = original.model_copy(deep=True)
        ident = item.line_item_id
        if item.sign_family == "sign_box":
            if not item.face_count:
                issues[ident] = f"Item {ident}: provide faces per sign in details before gauging sign-box panels."
                continue
            if item.quantity:
                item.quantity *= item.face_count
        elif item.sign_family == "acrylic_letters":
            if not all((item.letter_count, item.max_letter_width_in, item.max_letter_height_in)):
                issues[ident] = f"Item {ident}: provide total letters and maximum letter dimensions in details before gauging."
                continue
            item.width_in, item.height_in, item.quantity = item.max_letter_width_in, item.max_letter_height_in, item.letter_count
        if ident in material_conflicts:
            issues[ident] = material_conflicts[ident]
            continue
        missing = [name for name, value in (("quantity", item.quantity), ("width", item.width_in), ("height", item.height_in), ("material", catalog.get(item.panel_material_id))) if not value]
        if missing:
            issues[ident] = f"Item {ident}: provide {', '.join(missing)} before material gauging."
            continue
        selected = next((size for size in STANDARD_SIZES if fits(item, *size)), None)
        if selected is None:
            if item.custom_stock_width_in and item.custom_stock_height_in and item.custom_stock_source and fits(item, item.custom_stock_width_in, item.custom_stock_height_in):
                selected = (item.custom_stock_width_in, item.custom_stock_height_in)
            else:
                issues[ident] = f"Item {ident}: {item.width_in:g} x {item.height_in:g} in does not fit 4 x 8 ft or 5 x 10 ft stock with 0.25 in edge margins (rotation {'allowed' if item.allow_rotation else 'disabled'}). Review larger-stock research and confirm supplier dimensions."
                oversized.append(item)
                continue
        groups[(item.panel_material_id, *selected)].append(item)
    plan = ProductionPlan()
    for (material_id, width, height), rows in groups.items():
        try:
            calculation = calculate_mixed_sheet_material(material_id=material_id,
                part_batches=[(r.line_item_id, r.width_in, r.height_in, r.quantity, r.allow_rotation) for r in rows],
                stock_width_in=width, stock_height_in=height)
        except ValueError as error:
            for row in rows:
                issues[row.line_item_id] = str(error)
            continue
        plan.sheet_calculations.append(calculation)
        plan.bom.append(BOMLine(sku=material_id, description=f"{catalog[material_id]['material']}, {width:g} x {height:g} in stock", quantity=calculation.sheets_required, unit="sheet", source=Provenance.CALCULATED,
            notes=["Panel blanks only; supplier stock availability and material grade require confirmation."]))
    plan.sheet_calculation = next(iter(plan.sheet_calculations), None)
    return plan, issues, oversized
