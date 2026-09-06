import type { ProjectStatus } from "@/lib/types";

export function StatusBadge({ status }: { status: ProjectStatus }) {
  return <span className={`status status-${status}`}>{status.replaceAll("_", " ")}</span>;
}

