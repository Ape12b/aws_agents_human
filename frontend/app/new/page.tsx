"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

const EXAMPLE = `Project: NYU Langone – Floor 4

100 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic and painted black. White raised acrylic letters with raster Braille. Interior installation. Use VHB and silicone.

200 wayfinding signs, 60 x 10 inches, fabricated from 1/8-inch aluminum with printed graphics. Interior installation. Use mechanical fasteners.`;

export default function NewProjectPage() {
  const router = useRouter();
  const [summary, setSummary] = useState(EXAMPLE);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    if (!submitting) return;
    const start = Date.now();
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [submitting]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setElapsed(0);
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
      <p className="journey-caption">01 · Describe <span>→</span> 02 · Review <span>→</span> 03 · Gauge</p>
      <section className="intake-heading">
        <p className="eyebrow">New production project</p>
        <h1>From sign brief to material plan</h1>
        <p className="lede">Describe the signs you need. Review the extracted rows, confirm materials, and see how your parts fit on stock sheets.</p>
      </section>
      <form className="panel intake-form" onSubmit={submit}>
        <div className="boundary-note"><strong>Human review boundary</strong><span>The agent extracts a draft sheet. You review it before material gauging. It does not interpret contractual, accessibility, structural, or code requirements.</span></div>
        <label htmlFor="summary">Approved project summary</label>
        <textarea id="summary" value={summary} onChange={(e) => setSummary(e.target.value)} rows={10} disabled={submitting} minLength={20} required />
        <div className="form-footer"><span>{summary.length.toLocaleString()} characters</span><button className="button button-primary button-large" disabled={submitting}>{submitting ? "Creating project sheet…" : "Create editable project sheet"}</button></div>
        {submitting && <div className="extraction-progress" role="status"><span className="activity-dot" /><div><strong>Creating your editable sign schedule · {elapsed}s</strong><p>{elapsed < 20 ? "Extracting sign types, quantities, dimensions and materials. You will review these before calculations run." : "Still waiting for extraction. Keep this page open to avoid submitting the same brief twice."}</p></div></div>}
        {error && <div className="callout callout-error">{error}</div>}
      </form>
    </div>
  );
}

