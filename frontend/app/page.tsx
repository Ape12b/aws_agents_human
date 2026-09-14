"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ProjectActions } from "@/components/project-actions";
import { StatusBadge } from "@/components/status-badge";
import { api } from "@/lib/api";
import type { Project } from "@/lib/types";

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [error, setError] = useState("");
  const [archived, setArchived] = useState(false);
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listProjects(true).then(setProjects).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  }, []);

  const active = projects.filter(p => !p.archived_at);
  const visible = projects.filter(p => Boolean(p.archived_at) === archived);
  const blocked = active.filter((project) => project.status === "blocked").length;
  const waiting = active.filter((project) => ["draft", "needs_information", "ready_for_review"].includes(project.status)).length;

  return (
    <div className="page-shell">
      <section className="hero-row">
        <div>
          <p className="eyebrow">Estimator workspace</p>
          <h1>Production projects</h1>
          <p className="lede">Turn approved sign briefs into reviewed material plans. Pick up a project or start with a new brief.</p>
        </div>
        <Link href="/new" className="button button-primary button-large">Create from approved brief</Link>
      </section>

      <section className="metrics" aria-label="Project summary">
        <article><span>Active projects</span><strong>{active.length}</strong></article>
        <article><span>Waiting for review</span><strong>{waiting}</strong></article>
        <article className={blocked ? "metric-warning" : ""}><span>Blocked</span><strong>{blocked}</strong></article>
      </section>

      <section className="panel">
        <div className="panel-heading"><div><p className="eyebrow">Current work</p><h2>{archived ? "Archived projects" : "Project queue"}</h2></div><div className="project-action-buttons"><button className="button" aria-pressed={!archived} onClick={() => setArchived(false)}>Active</button><button className="button" aria-pressed={archived} onClick={() => setArchived(true)}>Archived</button></div></div>
        {notice && <p role="status" className="callout callout-success">{notice}</p>}
        {loading && <div className="empty-state">Loading project queue…</div>}
        {error && <div className="callout callout-error">{error}</div>}
        {!loading && !error && visible.length === 0 && (
          <div className="empty-state"><h3>{archived ? "No archived projects" : "No active projects"}</h3><p>{archived ? "Archived projects appear here and can be restored." : "Create a project or restore one from the Archived list."}</p></div>
        )}
        {visible.length > 0 && (
          <div className="project-list">
            {visible.map((project) => (
              <article className="project-entry" key={project.id} data-project-id={project.id}>
              <Link href={`/projects/${project.id}`} className="project-row" key={project.id}>
                <div><strong>{project.name}</strong><span>{project.customer ?? "Customer not provided"}</span></div>
                <div><StatusBadge status={project.status} /></div>
                <div className="row-meta"><span>v{project.version}</span><span>{new Date(project.updated_at).toLocaleDateString()}</span></div>
                <span className="row-arrow">→</span>
              </Link>
              <ProjectActions project={project} onChanged={updated => {setProjects(old => old.map(p => p.id === updated.id ? updated : p)); setNotice(`${updated.name} ${updated.archived_at ? "archived. Find it in Archived." : "restored to Active."}`);}} onDeleted={id => {setProjects(old => old.filter(p => p.id !== id)); setNotice("Project permanently deleted.");}} />
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

