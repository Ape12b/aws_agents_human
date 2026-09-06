"use client";

import { FormEvent, use, useEffect, useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { SheetLayout } from "@/components/sheet-layout";
import { SpecificationTable } from "@/components/specification-table";
import { api } from "@/lib/api";
import type { Project } from "@/lib/types";

const LABELS: Record<string, string> = {
  sign_family: "Sign family", quantity: "Quantity", width_in: "Width", height_in: "Height",
  panel_material_id: "Panel material", thickness_in: "Thickness", finish: "Finish",
  paint_color: "Paint color", paint_code: "Paint code", graphics_method: "Graphics",
  braille_method: "Braille", environment: "Environment", mounting_surface: "Mounting surface",
  requested_mounting: "Requested mounting",
  depth_in: "Depth", face_count: "Faces per sign", illuminated: "Illuminated",
  lighting_system: "Lighting system", extrusion_sku: "Extrusion stock",
  letter_count: "Total letters", max_letter_width_in: "Maximum letter width",
  max_letter_height_in: "Maximum letter height", custom_operations: "Custom operations",
  custom_material_summary: "Custom materials",
};

function formatValue(key: string, value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (Array.isArray(value)) return value.join(" + ");
  if (["width_in", "height_in", "thickness_in", "depth_in", "max_letter_width_in", "max_letter_height_in"].includes(key)) return `${value}\″`;
  return String(value).replaceAll("_", " ");
}

export default function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [clarification, setClarification] = useState("");

  useEffect(() => { api.getProject(id).then(setProject).catch((e: Error) => setError(e.message)); }, [id]);

  async function act(name: string, operation: () => Promise<Project>) {
    setBusy(name); setError("");
    try { setProject(await operation()); } catch (e) { setError(e instanceof Error ? e.message : "Action failed"); }
    finally { setBusy(""); }
  }

  async function submitClarification(event: FormEvent) {
    event.preventDefault();
    setBusy("clarify"); setError(""); setNotice("");
    try {
      const updated = await api.clarify(id, clarification);
      setProject(updated);
      setClarification("");
      setNotice(updated.missing_fields.length
        ? "Replanned and saved as version " + updated.version + ". Still needed: " + updated.missing_fields.map((item) => LABELS[item.field] ?? item.field).join(", ") + "."
        : "Replanned and saved as version " + updated.version + ". The draft is ready for human review.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to replan the project");
    } finally {
      setBusy("");
    }
  }

  if (error && !project) return <div className="page-shell"><div className="callout callout-error">{error}</div></div>;
  if (!project) return <div className="page-shell"><div className="empty-state">Loading production plan…</div></div>;

  return (
    <div className="page-shell">
      <section className="project-header">
        <div><p className="eyebrow">Project {project.id.slice(0, 8)}</p><h1>{project.name}</h1><p>{project.customer ?? "Customer not provided"}</p></div>
        <div className="header-actions"><StatusBadge status={project.status} /><span>Version {project.version}</span></div>
      </section>
      {error && <div className="callout callout-error">{error}</div>}
      {notice && <div className="callout callout-success"><strong>Clarification processed</strong><span>{notice}</span></div>}
      {project.status === "blocked" && <div className="callout callout-warning"><strong>Production cannot begin</strong><span>{project.plan.production_assessment?.issues.join(" ") ?? project.plan.inventory_issues.map((issue) => issue.message).join(" ")} {project.plan.production_assessment?.actions[0]}</span></div>}
      {project.status === "in_production" && project.plan.production_assessment && <div className="callout callout-success"><strong>Production accepted</strong><span>Estimated {project.plan.production_assessment.estimated_days} days · Risk {project.plan.production_assessment.risk} · Rules-based estimate</span></div>}

      <div className="review-grid">
        <SpecificationTable project={project} />
        {project.missing_fields.length > 0 && <section className="panel decision-panel"><p className="eyebrow">Decision required</p><h2>Resolve open information</h2>{project.missing_fields.map((item) => <div className="question" key={item.field}><strong>{item.question}</strong><span>{item.reason}</span></div>)}<form onSubmit={submitClarification}><textarea value={clarification} onChange={(e) => setClarification(e.target.value)} rows={4} placeholder="Enter confirmed information or mark a field TBD…" required /><button className="button button-primary" disabled={busy === "clarify"}>{busy === "clarify" ? "Replanning…" : "Submit and replan"}</button></form></section>}

        {project.plan.sheet_calculation && <section className="panel"><p className="eyebrow">Deterministic calculation</p><h2>Sheet utilization</h2><div className="big-metric"><strong>{project.plan.sheet_calculation.sheets_required}</strong><span>sheets required</span></div><dl className="fact-list"><div><dt>Parts per sheet</dt><dd>{project.plan.sheet_calculation.parts_per_sheet}</dd></div><div><dt>Utilization</dt><dd>{project.plan.sheet_calculation.material_utilization_pct}%</dd></div><div><dt>Estimated waste</dt><dd>{project.plan.sheet_calculation.waste_pct}%</dd></div></dl></section>}

        {(project.plan.sheet_calculations?.length ? project.plan.sheet_calculations : project.plan.sheet_calculation ? [project.plan.sheet_calculation] : []).map((calculation) => <SheetLayout key={calculation.material_id} calculation={calculation} />)}

        {project.plan.linear_calculations.length > 0 && <section className="panel"><p className="eyebrow">Deterministic calculation</p><h2>Linear stock</h2>{project.plan.linear_calculations.map((item) => <div key={item.sku}><div className="big-metric"><strong>{item.pieces_required}</strong><span>{item.stock_length_ft}-ft lengths</span></div><dl className="fact-list"><div><dt>Required</dt><dd>{item.required_length_ft} ft</dd></div><div><dt>Purchased</dt><dd>{item.purchased_length_ft} ft</dd></div><div><dt>Estimated waste</dt><dd>{item.waste_pct}%</dd></div></dl></div>)}</section>}

        {project.plan.bom.length > 0 && <section className="panel span-two"><div className="panel-heading"><div><p className="eyebrow">Preliminary</p><h2>Bill of materials</h2></div></div><div className="table-wrap"><table><thead><tr><th>Item</th><th>SKU</th><th>Quantity</th><th>Source</th></tr></thead><tbody>{project.plan.bom.map((line) => <tr key={line.sku}><td><strong>{line.description}</strong><small>{line.notes[0]}</small></td><td className="mono">{line.sku}</td><td>{line.quantity} {line.unit}</td><td><em className={`source source-${line.source}`}>{line.source}</em></td></tr>)}</tbody></table></div></section>}

        {project.plan.routing.length > 0 && <section className="panel"><p className="eyebrow">Rules-based</p><h2>Production route</h2><ol className="route-list">{project.plan.routing.map((step) => <li key={step.sequence}><span>{step.sequence}</span><div><strong>{step.operation.replaceAll("_", " ")}</strong><small>{step.department}</small></div></li>)}</ol></section>}

        {project.plan.mounting_options.length > 0 && <section className="panel"><p className="eyebrow">Approval required</p><h2>Mounting option</h2>{project.plan.mounting_options.map((option) => <div key={option.id} className="mounting-option"><strong>{option.name}</strong><p>{option.rationale}</p>{option.warnings.map((warning) => <small key={warning}>• {warning}</small>)}</div>)}</section>}
      </div>

      <section className="approval-bar">
        <div><strong>Human-controlled release</strong><span>Approving confirms the estimator reviewed the specification, preliminary BOM, routing, and recommendations.</span></div>
        <div className="approval-actions">
          {project.status === "ready_for_review" && <button className="button button-primary button-large" onClick={() => act("approve", () => api.approve(id))} disabled={!!busy}>{busy === "approve" ? "Approving…" : "Approve project"}</button>}
          {project.status === "approved" && <button className="button button-primary button-large" onClick={() => act("release", () => api.release(id))} disabled={!!busy}>{busy === "release" ? "Releasing…" : "Release to production"}</button>}
          {project.status === "released" && <button className="button button-primary button-large" onClick={() => act("check", () => api.productionCheck(id))} disabled={!!busy}>{busy === "check" ? "Checking production…" : "Begin production check"}</button>}
        </div>
      </section>
    </div>
  );
}
