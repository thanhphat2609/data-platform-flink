import { useState } from "react";
import { Dialog } from "./Dialog";
import { ErrorBanner } from "./states";

interface Props {
  what: string;
  children: string; // what will happen
  onDelete: () => Promise<void>;
  onClose: () => void;
}

/** Everything that deletes asks first. The button says what it deletes. */
export function ConfirmDelete({ what, children, onDelete, onClose }: Props) {
  const [error, setError] = useState<unknown>(null);
  return (
    <Dialog label={`Delete ${what}?`} onClose={onClose}>
      <div className="dialog__body">
        <h2>Delete {what}?</h2>
        <p>{children}</p>
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Keep it
          </button>
          <button className="btn btn--danger" type="button" onClick={() => onDelete().then(onClose, setError)}>
            Delete {what}
          </button>
        </div>
      </div>
    </Dialog>
  );
}
