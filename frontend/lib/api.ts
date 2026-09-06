import type { Project } from "./types";

const API_URL = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listProjects: () => request<Project[]>("/projects", { cache: "no-store" }),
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
