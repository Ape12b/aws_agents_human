"use client";

import { useState } from "react";
import type { Project } from "@/lib/types";

type SheetCalculation = NonNullable<Project["plan"]["sheet_calculation"]>;

export function SheetLayout({ calculation, materialName }: { calculation: SheetCalculation; materialName?: string }) {
  const [selectedSheet, setSelectedSheet] = useState(0);
  const sheets = Array.from({ length: calculation.sheets_required }, (_, sheetId) => ({
    sheetId,
    placements: calculation.placements.filter((placement) => placement.sheet_id === sheetId),
  }));

  if (!calculation.placements.length) return null;
  const currentSheet = Math.min(selectedSheet, sheets.length - 1);

  function placementLabel(placement: SheetCalculation["placements"][number]) {
    return placement.line_item_id
      ? placement.line_item_id + "-" + (placement.line_item_part_number ?? placement.part_index + 1)
      : "P" + (placement.part_index + 1);
  }

  function itemColor(placement: SheetCalculation["placements"][number]) {
    const itemNumber = Number(placement.line_item_id?.replace(/\D/g, ""));
    return Number.isFinite(itemNumber) && itemNumber > 0 ? (itemNumber - 1) % 6 : placement.part_index % 6;
  }

  return (
    <section className="panel span-two">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Material layout</p>
          <h2>{materialName ?? calculation.material_id} · {calculation.stock_width_in}″ × {calculation.stock_height_in}″ stock</h2>
        </div>
        <span className="trust-note">Calculated placement · 0.125″ kerf</span>
      </div>
      <div className="layout-summary">
        <span><strong>{calculation.sheets_required}</strong> sheets</span>
        <span><strong>{calculation.material_utilization_pct}%</strong> utilization</span>
        <span><strong>{calculation.waste_pct}%</strong> unoccupied area</span>
        {calculation.largest_continuous_offcut_sq_in !== undefined &&
          <span><strong>{calculation.largest_continuous_offcut_sq_in} in²</strong> largest offcut</span>}
      </div>
      <div className="sheet-navigation" aria-label="Sheet navigation">
        <button className="button" disabled={currentSheet === 0} onClick={() => setSelectedSheet(currentSheet - 1)}>Previous sheet</button>
        <label>View sheet <select aria-label="View sheet" value={currentSheet} onChange={e => setSelectedSheet(Number(e.target.value))}>{sheets.map(s => <option key={s.sheetId} value={s.sheetId}>{s.sheetId + 1} of {sheets.length} · {s.placements.length} parts</option>)}</select></label>
        <button className="button" disabled={currentSheet === sheets.length - 1} onClick={() => setSelectedSheet(currentSheet + 1)}>Next sheet</button>
      </div>
      <div className="sheet-layout-grid">
        {sheets.filter(s => s.sheetId === currentSheet).map(({ sheetId, placements }) => (
          <figure className="sheet-figure" key={sheetId}>
            <figcaption>
              <strong>Sheet {sheetId + 1}</strong>
              <span>{calculation.stock_width_in}″ × {calculation.stock_height_in}″ · {placements.length} parts</span>
            </figcaption>
            <svg
              className="sheet-svg"
              viewBox={"0 0 " + calculation.stock_width_in + " " + calculation.stock_height_in}
              role="img"
              aria-label={"Sheet " + (sheetId + 1) + ", " + placements.length + " placed parts"}
            >
              <rect className="sheet-stock" x="0" y="0" width={calculation.stock_width_in} height={calculation.stock_height_in} />
              {placements.map((placement) => (
                <g className={"sheet-part sheet-part-" + itemColor(placement)} key={placement.part_index}>
                  <rect
                    x={placement.x_in}
                    y={placement.y_in}
                    width={placement.width_in}
                    height={placement.height_in}
                  >
                    <title>{placementLabel(placement) + ": " + placement.width_in + "″ × " + placement.height_in + "″" + (placement.rotated ? " rotated" : "")}</title>
                  </rect>
                  <text
                    x={placement.x_in + placement.width_in / 2}
                    y={placement.y_in + placement.height_in / 2}
                    dominantBaseline="middle"
                    textAnchor="middle"
                  >{placement.line_item_id ?? "P" + (placement.part_index + 1)}</text>
                </g>
              ))}
            </svg>
          </figure>
        ))}
      </div>
      <div className="sheet-legend">{Array.from(new Set(calculation.placements.map(p => p.line_item_id ?? "Parts"))).map(id => <span key={id}>Item {id} · {calculation.placements.filter(p => (p.line_item_id ?? "Parts") === id).length} parts across all sheets</span>)}</div>
      <p className="layout-note">Placement coordinates include the 0.25″ edge margin. Hover a part for its cut size and rotation.</p>
    </section>
  );
}
