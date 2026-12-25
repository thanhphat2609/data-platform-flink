import { Ban, CheckCircle2, Loader2, XCircle, type LucideIcon } from "lucide-react";
import type { QueryStatus } from "../api";

const LOOK: Record<QueryStatus, { label: string; color: string; Icon: LucideIcon }> = {
  starting: { label: "Starting", color: "queued", Icon: Loader2 },
  running: { label: "Running", color: "running", Icon: Loader2 },
  finished: { label: "Finished", color: "success", Icon: CheckCircle2 },
  stopped: { label: "Stopped", color: "cancelled", Icon: Ban },
  failed: { label: "Failed", color: "failed", Icon: XCircle },
};

/** Always an icon, a word and a color: never color alone. */
export function StatusBadge({ status }: { status: QueryStatus }) {
  const { label, color, Icon } = LOOK[status];
  return (
    <span className={`badge badge--${color}`}>
      <Icon size={14} aria-hidden="true" className={Icon === Loader2 ? "spin" : undefined} />
      {label}
    </span>
  );
}
