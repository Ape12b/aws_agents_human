"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Project, MaterialOption } from "@/lib/types";

type Row = Project["sign_items"][number];
const NUMBERS = new Set(["quantity", "width_in", "height_in", "thickness_in", "depth_in", "face_count", "letter_count", "max_letter_width_in", "max_letter_height_in", "extrusion_stock_length_ft", "custom_stock_width_in", "custom_stock_height_in"]);
const ARRAYS = new Set(["requested_mounting", "custom_operations"]);
const DETAILS = ["thickness_in", "finish", "paint_color", "paint_code", "graphics_method", "braille_method", "environment", "mounting_surface", "requested_mounting", "depth_in", "face_count", "illuminated", "lighting_system", "extrusion_sku", "letter_count", "max_letter_width_in", "max_letter_height_in", "custom_operations", "custom_material_summary"];

export function SpecificationTable({ project, onSaved, onDirty, pending }: {
  project: Project; pending: boolean; onSaved: (p: Project) => void; onDirty: (dirty: boolean) => void;
}) {
  const [rows, setRows] = useState(project.sign_items);
  const [materials, setMaterials] = useState<MaterialOption[]>([]);
  const [expanded, setExpanded] = useState(false);
  const [approved, setApproved] = useState<string[]>([]);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const editable = !project.archived_at && ["draft", "needs_information", "ready_for_review"].includes(project.status);
  useEffect(() => { api.materials().then(setMaterials).catch(e => setError(e.message)); }, []);
  useEffect(() => { setRows(project.sign_items); setDirty(false); setApproved([]); onDirty(false); }, [project]); // eslint-disable-line react-hooks/exhaustive-deps

  function edit(index: number, field: string, value: Row[string]) {
    setRows(old => old.map((row, i) => i === index ? {...row, [field]: value} : row));
    setApproved(old => old.filter(id => id !== String(rows[index].line_item_id)));
    setDirty(true); onDirty(true); setMessage("");
  }
  function input(row: Row, index: number, field: string) {
    const value = row[field];
    if (field === "illuminated") return <select aria-label={`Item ${row.line_item_id} illuminated`} value={value === null || value === undefined ? "" : String(value)} onChange={e => edit(index, field, e.target.value === "" ? null : e.target.value === "true")}><option value="">Not specified</option><option value="true">Yes</option><option value="false">No</option></select>;
    if (field === "environment") return <select aria-label={`Item ${row.line_item_id} environment`} value={String(value ?? "")} onChange={e => edit(index, field, e.target.value || null)}><option value="">Not specified</option><option>interior</option><option>exterior</option></select>;
    return <input aria-label={`Item ${row.line_item_id} ${field.replaceAll("_", " ")}`} type={NUMBERS.has(field) ? "number" : "text"} min={NUMBERS.has(field) ? "0.0001" : undefined} step={field === "quantity" || field === "face_count" || field === "letter_count" ? "1" : "any"} value={Array.isArray(value) ? value.join(", ") : String(value ?? "")} onChange={e => edit(index, field, !e.target.value ? (ARRAYS.has(field) ? [] : null) : NUMBERS.has(field) ? Number(e.target.value) : ARRAYS.has(field) ? e.target.value.split(",").map(v => v.trim()).filter(Boolean) : e.target.value)} />;
  }
  async function save() {
    setBusy(true); setError(""); setMessage("");
    try { const saved = await api.saveSheet(project.id, project.version, rows, approved); onSaved(saved); setMessage(`Sheet saved as version ${saved.version}. Run material gauging when ready.`); }
    catch(e) { setError(`${e instanceof Error ? e.message : "Save failed"} Your edits remain here and have not been confirmed saved. Reload to check the latest saved version before retrying.`); }
    finally { setBusy(false); }
  }
  return <section className="panel span-two editable-sheet">
    <div className="panel-heading"><div><p className="eyebrow">Step 1 · Review and edit</p><h2>Project sign sheet</h2><p>{dirty ? "Unsaved edits · save before gauging" : `Showing saved version ${project.version}`}</p></div><button className="button" onClick={() => setExpanded(!expanded)}>{expanded ? "Hide details" : "Edit all details"}</button></div>
    {error && <div role="alert" className="callout callout-error">{error}</div>}
    {message && message.includes(`version ${project.version}.`) && <div role="status" className="callout callout-success">{message}</div>}
    <fieldset disabled={!editable || busy || pending}>
    <div className="table-wrap"><table className="spec-table"><thead><tr><th>Item</th><th>Sign type</th><th>Qty</th><th>Width (in)</th><th>Height (in)</th><th>Material used</th><th>Rotation</th></tr></thead>
    <tbody>{rows.map((row, index) => {
      const id = String(row.line_item_id);
      const selected = materials.find(m => m.id === row.panel_material_id);
      const requested = String(row.requested_material ?? "");
      const signature = `${row.panel_material_id}|${row.thickness_in ?? "None"}|${row.requested_material ?? "None"}`;
      const requestedThickness = row.requested_thickness_in ?? row.thickness_in;
      const mismatch = selected && ((requested && selected.material.toLowerCase() !== requested.toLowerCase()) || ((requestedThickness != null && requestedThickness !== selected.thickness_in) || (row.thickness_in != null && row.thickness_in !== selected.thickness_in)));
      const needsApproval = dirty ? mismatch && project.material_approvals?.[id] !== signature : Boolean(project.material_conflicts?.[id]);
      return <Rows key={id}>
        <tr className={needsApproval ? "material-conflict" : ""}><td>{id}</td><td>{input(row,index,"description")}</td><td>{input(row,index,"quantity")}</td><td>{input(row,index,"width_in")}</td><td>{input(row,index,"height_in")}</td><td>
          <select aria-label={`Item ${id} material used`} value={String(row.panel_material_id ?? "")} onChange={e => edit(index,"panel_material_id",e.target.value || null)}><option value="">Select material…</option>{row.panel_material_id && !selected && <option value={String(row.panel_material_id)}>Unrecognized material — choose below</option>}{materials.map(m => <option key={m.id} value={m.id}>{m.thickness_in}″ {m.material}</option>)}</select>
          <small>Requested: {requested || "Not specified in the description"}</small>
          {!selected && <small className="field-warning">{requested ? `${requested} was extracted; select a matching catalog material, or review a replacement.` : "Choose material before gauging."}</small>}
          {needsApproval && <label className="conflict-approval"><strong>Material conflict</strong><span>Requested {requested || "material"}, {String(requestedThickness ?? "unspecified")} in. Selected {selected?.description}.</span><span><input type="checkbox" checked={approved.includes(id)} onChange={e => {setApproved(old => e.target.checked ? [...old,id] : old.filter(v => v !== id)); setDirty(true); onDirty(true);}} /> I approve this material change</span></label>}
          {mismatch && !needsApproval && <small>Material change approved</small>}
        </td><td><label><input type="checkbox" checked={row.allow_rotation !== false} onChange={e => edit(index,"allow_rotation",e.target.checked)} /> Allow 90°</label></td></tr>
        {project.gauging_issues?.[id] && <tr><td colSpan={7}><div className="callout callout-warning">{project.gauging_issues[id]}{dirty && " This message describes the saved version; save and gauge to update it."}</div></td></tr>}
        {expanded && <tr><td colSpan={7}><div className="sheet-details">{DETAILS.map(field => <label key={field}>{field.replaceAll("_", " ")}{input(row,index,field)}</label>)}<label>Sign family<select value={String(row.sign_family ?? "flat_panel")} onChange={e => edit(index,"sign_family",e.target.value)}>{["flat_panel","sign_box","acrylic_letters","thermoformed","miscellaneous"].map(v => <option key={v} value={v}>{v.replaceAll("_"," ")}</option>)}</select></label></div></td></tr>}
        {(!!project.stock_research?.[id]?.length || !!row.custom_stock_source) && <tr><td colSpan={7}><h3>Item {id} · Larger-stock research</h3><p>Supplier leads only. Confirm material, thickness, size and availability before entering approved stock.</p>{(project.stock_research?.[id] ?? []).map((lead,i) => <p key={i}>{lead.url && /^https?:\/\//.test(lead.url) ? <a href={lead.url} target="_blank" rel="noreferrer">{lead.title}</a> : <strong>{lead.title}</strong>}<small>{lead.snippet} {lead.status}</small></p>)}<div className="sheet-details"><label>Confirmed stock width (in){input(row,index,"custom_stock_width_in")}</label><label>Confirmed stock height (in){input(row,index,"custom_stock_height_in")}</label><label>Supplier confirmation / source{input(row,index,"custom_stock_source")}</label></div><p>Saving these dimensions confirms that you reviewed this stock source.</p></td></tr>}
      </Rows>;
    })}</tbody></table></div>
    {editable && <button className="button button-primary" type="button" onClick={save} disabled={busy || !dirty}>{busy ? "Saving sheet…" : "Save sheet"}</button>}
    </fieldset><p className="trust-note">Dimensions are inches. Standard planning stock: 4′ × 8′ and 5′ × 10′ for each material. Availability and grade require supplier confirmation. Missing fields can be saved.</p>
  </section>;
}

import { Fragment } from "react";
const Rows = Fragment;
