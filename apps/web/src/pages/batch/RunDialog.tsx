import { useState } from "react";
import { api, type BatchJob, type RunLine } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ErrorBanner } from "../../components/states";
import { Field } from "../../components/ui";

interface Props {
  job: BatchJob;
  onStarted: (runs: RunLine[]) => void;
  onClose: () => void;
}

/** Run now: for the last period, or once for every period of some days. */
export function RunDialog({ job, onStarted, onClose }: Props) {
  const [past, setPast] = useState(false);
  const [first, setFirst] = useState("");
  const [last, setLast] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const runs = await api.startRuns(job.id, past ? { first_day: first, last_day: last } : {});
      onClose();
      onStarted(runs);
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  };

  return (
    <Dialog label={`Run ${job.name}`} onClose={onClose}>
      <div className="dialog__body">
        <h2>Run {job.name}</h2>
        <fieldset className="choices">
          <legend>For which time?</legend>
          <label>
            <input type="radio" name="period" checked={!past} onChange={() => setPast(false)} />
            <span>
              The last period
              <span className="muted small">
                {job.cron ? "Between the last two times of the schedule" : "Yesterday"}
              </span>
            </span>
          </label>
          <label>
            <input type="radio" name="period" checked={past} onChange={() => setPast(true)} />
            <span>
              Past days
              <span className="muted small">One run for each period in them, one after another</span>
            </span>
          </label>
        </fieldset>
        {past && (
          <div className="form-grid">
            <Field label="First day">
              <input type="date" value={first} onChange={(event) => setFirst(event.target.value)} />
            </Field>
            <Field label="Last day">
              <input type="date" value={last} onChange={(event) => setLast(event.target.value)} />
            </Field>
          </div>
        )}
        <p className="small">It uses version {job.versions[0].number}, the newest one.</p>
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn btn--primary"
            type="button"
            disabled={busy || (past && (!first || !last))}
            onClick={() => void start()}
          >
            Start
          </button>
        </div>
      </div>
    </Dialog>
  );
}
