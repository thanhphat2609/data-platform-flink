import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type Ingestion, type SourceChange } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ErrorBanner } from "../../components/states";

function outcome({ breaks, type }: SourceChange): string {
  if (breaks) return type ? `It is copied on, as ${type}.` : "It is left out. Its old values stay, new rows have none.";
  return type ? `It is added, as ${type}. Rows from before have no value.` : "It is not copied: its type does not fit.";
}

/** What is different in the source, and what the next version of the copy makes of it. */
export function ChangesDialog({
  ingestion,
  mine,
  onClose,
}: {
  ingestion: Ingestion;
  mine: boolean;
  onClose: () => void;
}) {
  const navigate = useNavigate();
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const accept = () => {
    setSaving(true);
    setError(null);
    api.acceptChanges(ingestion.job.id).then(
      () => navigate(`/jobs/${ingestion.job.id}`),
      (failure) => {
        setError(failure);
        setSaving(false);
      },
    );
  };
  const title = `${ingestion.source} has changed`;
  return (
    <Dialog label={title} onClose={onClose}>
      <div className="dialog__body">
        <h2>{title}</h2>
        <dl className="changes">
          {ingestion.changes.map((change) => (
            <div key={change.text}>
              <dt>{change.text}</dt>
              <dd className="muted">{outcome(change)}</dd>
            </div>
          ))}
        </dl>
        <p>
          {mine
            ? "This makes a new version of the copy. Deploy it, and it goes on where it was."
            : `Only the team ${ingestion.job.team} can change this copy.`}
        </p>
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Close
          </button>
          {mine && (
            <button className="btn btn--primary" type="button" disabled={saving} onClick={accept}>
              {saving ? "Checking with Flink…" : "Make a new version"}
            </button>
          )}
        </div>
      </div>
    </Dialog>
  );
}
