import { Hourglass, Undo2 } from "lucide-react";
import type { ReactNode } from "react";
import type { Reviewed } from "../api";

/** Why a version may not run yet. Shows nothing when it may. `children`: what is true until then. */
export function ReviewState(props: { version: Reviewed & { number: number }; children?: ReactNode }) {
  const { number, review, reviewed_by, review_note } = props.version;
  if (review === "approved") return null;
  const [Icon, text] =
    review === "waiting"
      ? [Hourglass, `Version ${number} waits for a review by an admin.`]
      : [Undo2, `Version ${number} was sent back by ${reviewed_by}: ${review_note}`];
  return (
    <span className="review-state small">
      <Icon size={14} aria-hidden="true" />
      <span>
        {text}
        {review === "waiting" && props.children}
      </span>
    </span>
  );
}
