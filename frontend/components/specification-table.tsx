"use client";

import { useState } from "react";
import type { Project } from "@/lib/types";

const IMPORTANT_FIELDS = new Set([
  "line_item_id", "description", "quantity", "width_in", "height_in",
  "panel_material_id", "finish",
]);

const LABELS: Record<string, string> = {
  sign_family: "Sign family", thickness_in: "Thickness", paint_color: "Paint color",
  paint_code: "Paint code", graphics_method: "Graphics", braille_method: "Braille",
  environment: "Environment", mounting_surface: "Mounting surface",
  requested_mounting: "Requested mounting", depth_in: "Depth", face_count: "Faces per sign",
  illuminated: "Illuminated", lighting_system: "Lighting system", extrusion_sku: "Extrusion stock",
  extrusion_stock_length_ft: "Extrusion stock length", letter_count: "Total letters",
  max_letter_width_in: "Maximum letter width", max_letter_height_in: "Maximum letter height",
  custom_operations: "Custom operations", custom_material_summary: "Custom materials",
};

function display(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) return value.length ? value.join(" + ") : "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value).replaceAll("_", " ");
}

export function SpecificationTable({ project }: { project: Project }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <section className="panel span-two">
      <div className="panel-heading">
        <div><p className="eyebrow">Human review</p><h2>Structured sign schedule</h2></div>
        <button className="button" type="button" onClick={() => setExpanded(!expanded)}>
          {expanded ? "Hide details" : "Show all details"}
        </button>
      </div>
      <div className="table-wrap">
        <table className="spec-table">
          <thead><tr><th>Item</th><th>Sign</th><th>Qty</th><th>Finished size</th><th>Material</th><th>Finish</th><th>Review</th></tr></thead>
          <tbody>{project.sign_items.map((item, index) => {
            const itemId = String(item.line_item_id ?? "S" + String(index + 1).padStart(3, "0"));
            const hasMissing = project.missing_fields.some((field) => field.field.startsWith(itemId + "."));
            const details = Object.entries(item).filter(([key]) => !IMPORTANT_FIELDS.has(key));
            return <ItemRows key={itemId} item={item} itemId={itemId} hasMissing={hasMissing} expanded={expanded} details={details} />;
          })}</tbody>
        </table>
      </div>
      <p className="trust-note schedule-note">Each distinct size or sign type remains a separate production line item.</p>
    </section>
  );
}

function ItemRows({ item, itemId, hasMissing, expanded, details }: {
  item: Project["sign_items"][number]; itemId: string; hasMissing: boolean; expanded: boolean;
  details: Array<[string, string | number | boolean | string[] | null]>;
}) {
  return <>
    <tr>
      <td className="mono"><strong>{itemId}</strong></td>
      <td><strong>{display(item.description)}</strong><small>{display(item.sign_family)}</small></td>
      <td>{display(item.quantity)}</td>
      <td>{display(item.width_in)}″ × {display(item.height_in)}″</td>
      <td className="mono">{display(item.panel_material_id)}</td>
      <td>{display(item.finish)}</td>
      <td><em className={"source " + (hasMissing ? "source-missing" : "source-calculated")}>{hasMissing ? "needs info" : "structured"}</em></td>
    </tr>
    {expanded && <tr className="spec-detail-row"><td colSpan={7}><dl className="spec-details">
      {details.map(([key, value]) => <div key={key}><dt>{LABELS[key] ?? key.replaceAll("_", " ")}</dt><dd>{display(value)}</dd></div>)}
    </dl></td></tr>}
  </>;
}
