"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { StatusBadge } from "@/components/status-badge";
import { api } from "@/lib/api";
import type { Project } from "@/lib/types";

export default function DashboardPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.listProjects().then(setProjects).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  }, []);

  const blocked = projects.filter((project) => project.status === "blocked").length;
  const waiting = projects.filter((project) => ["needs_information", "ready_for_review"].includes(project.status)).length;

  return (
    <div className="page-shell">
      <section className="hero-row">
        <div>
          <p className="eyebrow">Estimator workspace</p>
          <h1>Production projects</h1>
          <p className="lede">The agent handles setup and calculations. Your team owns every consequential decision.</p>
        </div>
        <Link href="/new" className="button button-primary button-large">Create from approved brief</Link>
      </section>

      <section className="metrics" aria-label="Project summary">
        <article><span>Active projects</span><strong>{projects.length}</strong></article>
        <article><span>Waiting for review</span><strong>{waiting}</strong></article>
        <article className={blocked ? "metric-warning" : ""}><span>Blocked</span><strong>{blocked}</strong></article>
      </section>

      <section className="panel">
        <div className="panel-heading"><div><p className="eyebrow">Current work</p><h2>Project queue</h2></div></div>
        {loading && <div className="empty-state">Loading project queue…</div>}
        {error && <div className="callout callout-error">{error}</div>}
        {!loading && !error && projects.length === 0 && (
          <div className="empty-state"><h3>No projects yet</h3><p>Start with an estimator-approved summary.</p><Link className="text-link" href="/new">Create the first project →</Link></div>
        )}
        {projects.length > 0 && (
          <div className="project-list">
            {projects.map((project) => (
              <Link href={`/projects/${project.id}`} className="project-row" key={project.id}>
                <div><strong>{project.name}</strong><span>{project.customer ?? "Customer not provided"}</span></div>
                <div><StatusBadge status={project.status} /></div>
                <div className="row-meta"><span>v{project.version}</span><span>{new Date(project.updated_at).toLocaleDateString()}</span></div>
                <span className="row-arrow">→</span>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

