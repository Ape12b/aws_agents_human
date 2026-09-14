"use client";
import { useId, useState } from "react";
import { api } from "@/lib/api";
import type { Project } from "@/lib/types";

export function ProjectActions({project, onChanged, onDeleted}: {project: Project; onChanged: (p: Project) => void; onDeleted: (id: string) => void}) {
  const [confirming, setConfirming] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const dialogId = useId();
  async function archive() {
    setBusy(true); setError("");
    try { onChanged(await (project.archived_at ? api.restore : api.archive)(project.id, project.version)); }
    catch(e) { setError(e instanceof Error ? e.message : "Unable to update project"); }
    finally { setBusy(false); }
  }
  async function remove(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try { await api.deleteProject(project.id, project.version, name); onDeleted(project.id); }
    catch(e) { setError(e instanceof Error ? e.message : "Unable to delete project"); }
    finally { setBusy(false); }
  }
  return <div className="project-management">
    <div className="project-action-buttons"><button className="button" disabled={busy || confirming} onClick={archive}>{project.archived_at ? "Restore" : "Archive"}</button><button className="button button-danger" disabled={busy} onClick={() => {setConfirming(true); setName(""); setError("");}}>Delete</button></div>
    {error && <p role="alert" className="field-warning">{error}</p>}
    {confirming && <form className="delete-confirmation" role="alertdialog" aria-labelledby={dialogId} onSubmit={remove}>
      <h3 id={dialogId}>Permanently delete {project.name}?</h3><p>This removes the saved project, sheet, calculations and history from the app. It cannot be restored here. Project ID: {project.id.slice(0,8)}.</p>
      <label>Type the project name to confirm<input autoFocus value={name} onChange={e => setName(e.target.value)} disabled={busy} autoComplete="off" /></label>
      <div className="project-action-buttons"><button type="button" className="button" disabled={busy} onClick={() => setConfirming(false)}>Cancel</button><button type="submit" className="button button-danger" disabled={busy || name !== project.name}>{busy ? "Deleting…" : "Permanently delete"}</button></div>
    </form>}
  </div>;
}
