"use client";

import { FormEvent, use, useEffect, useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { MaterialPlanSummary } from "@/components/material-plan-summary";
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
  const [dirty, setDirty] = useState(false);

  useEffect(() => { api.getProject(id).then(setProject).catch((e: Error) => setError(e.message)); }, [id]);

  async function act(name: string, operation: () => Promise<Project>) {
    setBusy(name); setError(""); setNotice("");
    try { const saved = await operation(); setProject(saved); setNotice(`Saved version ${saved.version}. ${Object.keys(saved.gauging_issues ?? {}).length ? "Some items need attention; see their row messages." : "Action completed."}`); } catch (e) { setError((e instanceof Error ? e.message : "Action failed") + " The screen still shows the last confirmed saved version. Reload to check the latest state before retrying."); }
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
        ? "Sheet updated and saved as version " + updated.version + ". Still needed: " + updated.missing_fields.map((item) => LABELS[item.field] ?? item.field).join(", ") + "."
        : "Sheet updated and saved as version " + updated.version + ". Run material gauging when ready.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to replan the project");
    } finally {
      setBusy("");
    }
  }

  if (error && !project) return <div className="page-shell"><div className="callout callout-error">{error}</div></div>;
  if (!project) return <div className="page-shell"><div className="empty-state">Loading project sheet…</div></div>;

  return (
    <div className="page-shell">
      <section className="project-header">
        <div><p className="eyebrow">Project {project.id.slice(0, 8)}</p><h1>{project.name}</h1><p>{project.customer ?? "Customer not provided"}</p></div>
        <div className="header-actions"><StatusBadge status={project.status} /><span>Version {project.version}</span></div>
      </section>
      {project.archived_at && <div className="callout callout-warning">This project is archived and read-only. <a href="/">Restore it from the Archived list</a> to make changes.</div>}
      {error && <div className="callout callout-error">{error}</div>}
      {notice && <div className="callout callout-success"><strong>Project updated</strong><span>{notice}</span></div>}
      {project.status === "blocked" && <div className="callout callout-warning"><strong>Production cannot begin</strong><span>{project.plan.production_assessment?.issues.join(" ") ?? project.plan.inventory_issues.map((issue) => issue.message).join(" ")} {project.plan.production_assessment?.actions[0]}</span></div>}
      {project.status === "in_production" && project.plan.production_assessment && <div className="callout callout-success"><strong>Production accepted</strong><span>Estimated {project.plan.production_assessment.estimated_days} days · Risk {project.plan.production_assessment.risk} · Rules-based estimate</span></div>}

      <ol className="workflow-steps" aria-label="Project workflow"><li className="complete"><span>✓</span><div><strong>Brief captured</strong><small>{project.sign_items.length} sign types extracted</small></div></li><li className={dirty || project.workflow_stage !== "gauged" ? "current" : "complete"}><span>2</span><div><strong>Review the sheet</strong><small>{dirty ? "Unsaved changes" : "Confirm dimensions and materials"}</small></div></li><li className={project.workflow_stage === "gauged" && !dirty ? "current" : ""}><span>3</span><div><strong>Plan the stock</strong><small>Review layouts and quantities</small></div></li></ol>
      <details className="source-brief"><summary>View original approved brief</summary><p>{project.source_summary}</p></details>
      <div className="review-grid">
        <SpecificationTable project={project} pending={!!busy} onSaved={setProject} onDirty={setDirty} />
        <section className="panel span-two"><p className="eyebrow">Step 2 · Material gauging</p><h2>Calculate sheet requirements</h2><p>Save the quantity, finished width, height and material for each row. Gauging tests 4′ × 8′, then 5′ × 10′ stock with 0.25″ edge margins and 0.125″ kerf. Approve any material conflicts first.</p>
        <p>{dirty ? "Save your edits before calculating." : project.workflow_stage === "gauged" ? "Results below belong to this saved version." : "No gauging results for the current sheet."}</p>
        {!project.archived_at && ["draft", "needs_information", "ready_for_review"].includes(project.status) && <div className="gauging-actions"><button className="button button-primary" disabled={!!busy || dirty || !!project.archived_at} onClick={() => act("gauge", () => api.gauge(id, project.version))}>{busy === "gauge" ? "Calculating…" : "Gauge materials"}</button>
        {Object.values(project.gauging_issues ?? {}).some(message => message.includes("does not fit 4 x 8")) && <button className="button" disabled={!!busy || dirty || !!project.archived_at} onClick={() => act("research", () => api.researchStock(id, project.version))}>{busy === "research" ? "Searching suppliers…" : "Research larger stock"}</button>}</div>}
        </section>


        <MaterialPlanSummary project={project} dirty={dirty} />

        {(project.plan.sheet_calculations?.length ? project.plan.sheet_calculations : project.plan.sheet_calculation ? [project.plan.sheet_calculation] : []).map((calculation) => <SheetLayout key={`${calculation.material_id}-${calculation.stock_width_in}-${calculation.stock_height_in}`} calculation={calculation} materialName={project.plan.bom.find(line => line.sku === calculation.material_id)?.description.split(",")[0]} />)}

        {project.missing_fields.filter(item => !item.field.endsWith("panel_material_id")).length > 0 && <details className="panel decision-panel span-two"><summary>Production details · needed before release</summary><p className="eyebrow">Decision required</p><h2>Resolve open information</h2>{project.missing_fields.filter(item => !item.field.endsWith("panel_material_id")).map((item) => <div className="question" key={item.field}><strong>{item.question}</strong><span>{item.reason}</span></div>)}<form onSubmit={submitClarification}><textarea value={clarification} onChange={(e) => setClarification(e.target.value)} rows={4} placeholder="Optional: add confirmed details here, or edit the sheet above." required /><button className="button button-primary" disabled={!!busy || dirty || !!project.archived_at}>{busy === "clarify" ? "Updating sheet…" : "Update sheet from notes"}</button></form></details>}

        {project.plan.linear_calculations.length > 0 && <section className="panel"><p className="eyebrow">Deterministic calculation</p><h2>Linear stock</h2>{project.plan.linear_calculations.map((item) => <div key={item.sku}><div className="big-metric"><strong>{item.pieces_required}</strong><span>{item.stock_length_ft}-ft lengths</span></div><dl className="fact-list"><div><dt>Required</dt><dd>{item.required_length_ft} ft</dd></div><div><dt>Purchased</dt><dd>{item.purchased_length_ft} ft</dd></div><div><dt>Estimated waste</dt><dd>{item.waste_pct}%</dd></div></dl></div>)}</section>}

        {project.plan.bom.length > 0 && <section className="panel span-two"><div className="panel-heading"><div><p className="eyebrow">Preliminary</p><h2>Bill of materials</h2></div></div><div className="table-wrap"><table><thead><tr><th>Item</th><th>SKU</th><th>Quantity</th><th>Source</th></tr></thead><tbody>{project.plan.bom.map((line) => <tr key={`${line.sku}-${line.description}`}><td><strong>{line.description}</strong><small>{line.notes[0]}</small></td><td className="mono">{line.sku}</td><td>{line.quantity} {line.unit}</td><td><em className={`source source-${line.source}`}>{line.source}</em></td></tr>)}</tbody></table></div></section>}

        {project.plan.routing.length > 0 && <section className="panel"><p className="eyebrow">Rules-based</p><h2>Production route</h2><ol className="route-list">{project.plan.routing.map((step) => <li key={step.sequence}><span>{step.sequence}</span><div><strong>{step.operation.replaceAll("_", " ")}</strong><small>{step.department}</small></div></li>)}</ol></section>}

        {project.plan.mounting_options.length > 0 && <section className="panel"><p className="eyebrow">Approval required</p><h2>Mounting option</h2>{project.plan.mounting_options.map((option) => <div key={option.id} className="mounting-option"><strong>{option.name}</strong><p>{option.rationale}</p>{option.warnings.map((warning) => <small key={warning}>• {warning}</small>)}</div>)}</section>}
      </div>

      <section className="approval-bar">
        <div><strong>Human-controlled release</strong><span>Approving confirms the estimator reviewed the saved specification and material results. Resolve remaining production details before release.</span></div>
        <div className="approval-actions">
          {project.status === "ready_for_review" && <button className="button button-primary button-large" onClick={() => act("approve", () => api.approve(id))} disabled={!!busy || dirty || !!project.archived_at}>{busy === "approve" ? "Approving…" : "Approve project"}</button>}
          {project.status === "approved" && <button className="button button-primary button-large" onClick={() => act("release", () => api.release(id))} disabled={!!busy || dirty || !!project.archived_at}>{busy === "release" ? "Releasing…" : "Release to production"}</button>}
          {project.status === "released" && <button className="button button-primary button-large" onClick={() => act("check", () => api.productionCheck(id))} disabled={!!busy || dirty || !!project.archived_at}>{busy === "check" ? "Checking production…" : "Begin production check"}</button>}
        </div>
      </section>
    </div>
  );
}
