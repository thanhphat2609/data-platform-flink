// The states that every page shares: loading, empty, error, not found.
import { AlertCircle, Compass, Loader2, RotateCw, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../api";

/** Plain words for an error, and what to do about it. */
function describe(error: unknown): { message: string; advice?: string } {
  if (error instanceof ApiError && error.status === 503)
    return { message: `${error.message}.`, advice: "Try again in a moment. If it goes on, tell your data team." };
  if (error instanceof ApiError && error.status >= 500)
    return { message: "The server could not do this.", advice: "Try again. If it goes on, tell your data team." };
  if (error instanceof TypeError)
    return { message: "Cannot reach the server.", advice: "Check your connection, then try again." };
  return { message: error instanceof Error ? error.message : String(error) };
}

export function ErrorBanner({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null;
  const { message, advice } = describe(error);
  return (
    <div className="banner banner--error" role="alert">
      <AlertCircle size={16} aria-hidden="true" />
      <span className="banner__text">
        {message}
        {advice && <span className="banner__advice"> {advice}</span>}
      </span>
      {onRetry && (
        <button className="btn btn--ghost banner__action" type="button" onClick={onRetry}>
          <RotateCw size={14} aria-hidden="true" />
          Try again
        </button>
      )}
    </div>
  );
}

/** Appears after a short delay, so that fast loads do not flash. */
export function Loading({ what }: { what: string }) {
  return (
    <div className="loading" role="status">
      <Loader2 size={16} className="spin" aria-hidden="true" />
      Loading {what}…
    </div>
  );
}

/** Nothing here yet: why, and what to do next. */
export function Empty(props: { title: string; icon: LucideIcon; action?: ReactNode; children: ReactNode }) {
  const { title, icon: Icon, action, children } = props;
  return (
    <div className="empty">
      <Icon size={24} aria-hidden="true" />
      <p className="empty__title">{title}</p>
      <div className="empty__text">{children}</div>
      {action && <div className="empty__action">{action}</div>}
    </div>
  );
}

export function NotFound() {
  const home = (
    <Link className="btn btn--secondary" to="/">
      Go to Worksheets
    </Link>
  );
  return (
    <Empty icon={Compass} title="Page not found" action={home}>
      The address may be mistyped, or the page has moved.
    </Empty>
  );
}
