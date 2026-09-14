import type { Project, MaterialOption } from "./types";

const API_URL = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    if (response.status === 504 || response.status === 408) {
      throw new Error("The request timed out. It may still finish in the background. Check the project list or refresh this project before submitting again.");
    }
    const message = await response.text();
    if (response.headers.get("Content-Type")?.includes("application/json")) {
      try {
        const parsed = JSON.parse(message);
        if (Array.isArray(parsed.detail)) throw new Error(parsed.detail.map((d: {loc: Array<string | number>; msg: string}) => `${d.loc.filter(v => v !== "body").join(" → ")}: ${d.msg}`).join("; "));
      } catch (error) { if (error instanceof Error && !(error instanceof SyntaxError)) throw error; }
    }
    const isHtml = response.headers.get("Content-Type")?.includes("text/html") || /^\s*</.test(message);
    throw new Error(isHtml || !message
      ? `The service could not complete the request (HTTP ${response.status}). Please try again shortly.`
      : message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  archive: (id: string, version: number) => request<Project>(`/projects/${id}/archive`, {method: "POST", body: JSON.stringify({version})}),
  restore: (id: string, version: number) => request<Project>(`/projects/${id}/restore`, {method: "POST", body: JSON.stringify({version})}),
  deleteProject: (id: string, version: number, confirmation_name: string) => request<void>(`/projects/${id}`, {method: "DELETE", body: JSON.stringify({version, confirmation_name})}),
  materials: () => request<MaterialOption[]>("/materials"),
  saveSheet: (id: string, version: number, sign_items: Project["sign_items"], approve_material_changes: string[]) =>
    request<Project>(`/projects/${id}/sheet`, { method: "PATCH", body: JSON.stringify({version, sign_items, approve_material_changes}) }),
  gauge: (id: string, version: number) => request<Project>(`/projects/${id}/gauge`, {method: "POST", body: JSON.stringify({version})}),
  researchStock: (id: string, version: number) => request<Project>(`/projects/${id}/stock-research`, {method: "POST", body: JSON.stringify({version})}),
  listProjects: (includeArchived = false) => request<Project[]>(`/projects?include_archived=${includeArchived}`, { cache: "no-store" }),
  getProject: (id: string) => request<Project>(`/projects/${id}`, { cache: "no-store" }),
  createProject: (sourceSummary: string) =>
    request<Project>("/projects/intake", {
      method: "POST",
      body: JSON.stringify({ source_summary: sourceSummary }),
    }),
  clarify: (id: string, clarification: string) =>
    request<Project>(`/projects/${id}/clarifications`, {
      method: "POST",
      body: JSON.stringify({ clarification }),
    }),
  approve: (id: string) =>
    request<Project>(`/projects/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ actor_id: "demo-estimator" }),
    }),
  release: (id: string) =>
    request<Project>(`/projects/${id}/release`, {
      method: "POST",
      body: JSON.stringify({ actor_id: "demo-estimator" }),
    }),
  productionCheck: (id: string) =>
    request<Project>(`/projects/${id}/production-check`, { method: "POST" }),
};
