import { Activity, Ban, CheckCircle2, Loader2, RefreshCw, XCircle, type LucideIcon } from "lucide-react";
import type { JobStatus, QueryStatus } from "../api";

const LOOK: Record<QueryStatus | JobStatus, { label: string; color: string; Icon: LucideIcon }> = {
  starting: { label: "Starting", color: "queued", Icon: Loader2 },
  running: { label: "Running", color: "running", Icon: Activity },
  restarting: { label: "Restarting", color: "cancelled", Icon: RefreshCw },
  stopping: { label: "Stopping", color: "queued", Icon: Loader2 },
  finished: { label: "Finished", color: "success", Icon: CheckCircle2 },
  stopped: { label: "Stopped", color: "cancelled", Icon: Ban },
  failed: { label: "Failed", color: "failed", Icon: XCircle },
};

/** Always an icon, a word and a color: never color alone. */
export function StatusBadge({ status }: { status: QueryStatus | JobStatus }) {
  const { label, color, Icon } = LOOK[status];
  return (
    <span className={`badge badge--${color}`}>
      <Icon size={14} aria-hidden="true" className={Icon === Loader2 ? "spin" : undefined} />
      {label}
    </span>
  );
}
