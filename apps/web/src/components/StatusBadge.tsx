import {
  Activity,
  Ban,
  CheckCircle2,
  Hourglass,
  Loader2,
  RefreshCw,
  SkipForward,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import type { JobStatus, QueryStatus, RunStatus } from "../api";

const LOOK: Record<QueryStatus | JobStatus | RunStatus, { label: string; color: string; Icon: LucideIcon }> = {
  starting: { label: "Starting", color: "queued", Icon: Loader2 },
  running: { label: "Running", color: "running", Icon: Activity },
  restarting: { label: "Restarting", color: "cancelled", Icon: RefreshCw },
  stopping: { label: "Stopping", color: "queued", Icon: Loader2 },
  queued: { label: "Queued", color: "queued", Icon: Hourglass },
  waiting: { label: "Waiting", color: "queued", Icon: Hourglass },
  succeeded: { label: "Succeeded", color: "success", Icon: CheckCircle2 },
  skipped: { label: "Skipped", color: "queued", Icon: SkipForward },
  cancelled: { label: "Cancelled", color: "cancelled", Icon: Ban },
  finished: { label: "Finished", color: "success", Icon: CheckCircle2 },
  stopped: { label: "Stopped", color: "cancelled", Icon: Ban },
  failed: { label: "Failed", color: "failed", Icon: XCircle },
};

/** Always an icon, a word and a color: never color alone. */
export function StatusBadge({ status }: { status: QueryStatus | JobStatus | RunStatus }) {
  const { label, color, Icon } = LOOK[status];
  return (
    <span className={`badge badge--${color}`}>
      <Icon size={14} aria-hidden="true" className={Icon === Loader2 ? "spin" : undefined} />
      {label}
    </span>
  );
}
