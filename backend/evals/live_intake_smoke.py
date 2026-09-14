"""Opt-in live Bedrock regression: python -m evals.live_intake_smoke (incurs inference charges)."""
import json
import logging
from time import perf_counter

from app.agent.service import StrandsIntakeAnalyzer

BRIEF = """Project: NYU Langone - Floor 5
100 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic and painted black. White raised acrylic letters with raster Braille. Interior installation. Use VHB and silicone.
200 room identification signs, 60 x 10 inches, fabricated from 1/8-inch Aluminum and painted black. White raised acrylic letters with raster Braille. Interior installation. Use VHB and silicone."""


def main():
    logging.basicConfig(level=logging.INFO)
    analyzer = StrandsIntakeAnalyzer("us.amazon.nova-lite-v1:0")
    previous = None
    for stage in ("intake", "clarification"):
        started = perf_counter()
        result = analyzer.analyze(
            source_summary=BRIEF,
            current_specifications=previous.sign_items if previous else None,
            clarification="Both items mount to painted drywall. Approved paint code is P-100 for both items." if previous else None,
        )
        print(json.dumps({"stage": stage, "seconds": round(perf_counter() - started, 3),
                          "items": [item.model_dump(exclude_none=True) for item in result.sign_items]}), flush=True)
        items = result.sign_items
        assert [item.quantity for item in items] == [100, 200]
        assert [item.width_in for item in items] == [8, 60]
        assert all(item.height_in == 10 and item.thickness_in == 0.125 for item in items)
        assert all(item.finish == "painted" and item.paint_color == "black" for item in items)
        assert items[0].panel_material_id == "ACRYLIC-NG-125-48X96"
        assert items[1].panel_material_id == "ALUMINUM-125"
        assert "aluminum" in (items[1].requested_material or "").lower()
        assert all(len(item.description) < 80 for item in items)
        assert all("raised acrylic letters" in (item.graphics_method or "").lower() and item.braille_method == "raster" for item in items)
        assert all({"vhb", "silicone"} <= {m.lower() for m in item.requested_mounting} for item in items)
        if previous:
            assert all(item.mounting_surface == "painted drywall" and item.paint_code == "P-100" for item in items)
        previous = result


if __name__ == "__main__":
    main()
