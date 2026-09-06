"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

const EXAMPLE = `Project: NYU Langone – Floor 4

100 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic and painted black. White raised acrylic letters with raster Braille. Interior installation. Use VHB and silicone.`;

export default function NewProjectPage() {
  const router = useRouter();
  const [summary, setSummary] = useState(EXAMPLE);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const project = await api.createProject(summary);
      router.push(`/projects/${project.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to analyze the project.");
      setSubmitting(false);
    }
  }

  return (
    <div className="page-shell narrow-shell">
      <div className="step-indicator"><span className="active">1</span><i /><span>2</span><i /><span>3</span></div>
      <section className="intake-heading">
        <p className="eyebrow">New production project</p>
        <h1>Start with the estimator’s approved brief</h1>
        <p className="lede">Do not upload contract drawings here. Enter the production facts confirmed during human review.</p>
      </section>
      <form className="panel intake-form" onSubmit={submit}>
        <div className="boundary-note"><strong>Human review boundary</strong><span>The agent structures and calculates. It does not interpret contractual, accessibility, structural, or code requirements.</span></div>
        <label htmlFor="summary">Approved project summary</label>
        <textarea id="summary" value={summary} onChange={(e) => setSummary(e.target.value)} rows={14} minLength={20} required />
        <div className="form-footer"><span>{summary.length.toLocaleString()} characters</span><button className="button button-primary button-large" disabled={submitting}>{submitting ? "Analyzing project…" : "Analyze and prepare draft"}</button></div>
        {error && <div className="callout callout-error">{error}</div>}
      </form>
    </div>
  );
}

