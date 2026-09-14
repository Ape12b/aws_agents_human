"use client";

import type { Project } from "@/lib/types";

export function MaterialPlanSummary({ project, dirty }: { project: Project; dirty: boolean }) {
  const calculations = project.plan.sheet_calculations?.length ? project.plan.sheet_calculations : project.plan.sheet_calculation ? [project.plan.sheet_calculation] : [];
  if (!calculations.length) return null;
  const sheets = calculations.reduce((sum, c) => sum + c.sheets_required, 0);
  const stockArea = calculations.reduce((sum, c) => sum + c.sheets_required * c.stock_width_in * c.stock_height_in, 0);
  const usedArea = calculations.reduce((sum, c) => sum + c.placements.reduce((area, p) => area + p.width_in * p.height_in, 0), 0);
  const parts = calculations.reduce((sum, c) => sum + c.placements.length, 0);
  const issues = Object.entries(project.gauging_issues ?? {});
  function downloadPlan() {
    const rows: (string | number)[][] = [
      ["SignFlow material plan", project.name], ["Saved version", project.version],
      ["Coverage", issues.length ? "PARTIAL: see excluded items below" : "All gauged items"],
      ["Scope", "Panel blanks only; stock availability and grade require confirmation"], [],
      ["Material SKU", "Stock width (in)", "Stock height (in)", "Sheets", "Placed blanks", "Utilization (%)"],
      ...calculations.map(c => [c.material_id, c.stock_width_in, c.stock_height_in, c.sheets_required, c.placements.length, c.material_utilization_pct]), [],
      ["Sign item", "Description", "Quantity", "Width (in)", "Height (in)", "Material selected", "Gauging issue"],
      ...project.sign_items.map(item => [String(item.line_item_id ?? ""), String(item.description ?? ""), String(item.quantity ?? ""), String(item.width_in ?? ""), String(item.height_in ?? ""), String(item.panel_material_id ?? ""), project.gauging_issues?.[String(item.line_item_id)] ?? ""]),
    ];
    const escape = (value: string | number) => {
      const text = String(value);
      const safe = /^[\s]*[=+@-]/.test(text) ? "'" + text : text;
      return '"' + safe.replaceAll('"', '""') + '"';
    };
    const url = URL.createObjectURL(new Blob(["\uFEFF" + rows.map(row => row.map(escape).join(",")).join("\r\n")], {type: "text/csv;charset=utf-8"}));
    const link = document.createElement("a"); link.href = url; link.download = `signflow-${project.id.slice(0,8)}-v${project.version}.csv`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <section className="panel span-two plan-overview" aria-label="Material plan summary">
    <div className="panel-heading"><div><p className="eyebrow">Calculated from saved version {project.version}</p><h2>Sheet utilization</h2><p>{dirty ? "Saved results only â€” save and gauge again to include your edits." : issues.length ? "Partial plan â€” unresolved items are excluded from these totals." : "Your panel stock plan is ready to review."}</p></div><span className={`status ${dirty || issues.length ? "status-needs_information" : "status-approved"}`}>{dirty ? "Edits not included" : issues.length ? "Partial results" : "Materials gauged"}</span></div>
    <div className="plan-metrics"><div><strong>{sheets}</strong><span>stock sheets</span></div><div><strong>{parts.toLocaleString()}</strong><span>panel blanks placed</span></div><div><strong>{stockArea ? (usedArea / stockArea * 100).toFixed(1) : "0"}%</strong><span>total stock area used</span></div><div><strong>{new Set(calculations.map(c => c.material_id)).size}</strong><span>materials calculated</span></div></div>
    {issues.length > 0 && <div className="plan-exclusions"><strong>Needs attention</strong>{issues.map(([id, message]) => <p key={id}>Item {id}: {message}</p>)}</div>}
    <button className="button" disabled={dirty} onClick={downloadPlan}>Download material plan (CSV)</button>
    <p className="trust-note">Panel blanks only. Unoccupied area includes margins, kerf and offcuts; it is not a measured waste saving. Review stock availability before ordering.</p>
  </section>;
}
