import { useState, type FormEvent } from "react";
import { api, type Job, type ReadFrom } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ReadFromSelect } from "../../components/ReadFromSelect";
import { ErrorBanner } from "../../components/states";

interface Props {
  job: Job;
  version: number;
  onStarted: () => void;
  onClose: () => void;
}

/** Try a version without touching the job that runs. */
export function TestDialog({ job, version, onStarted, onClose }: Props) {
  const [from, setFrom] = useState<ReadFrom>("1h");
  const [error, setError] = useState<unknown>(null);
  const start = (event: FormEvent) => {
    event.preventDefault();
    api.startTrial(job.id, version, from).then(onStarted, setError);
  };
  const title = `Test version ${version}`;
  return (
    <Dialog label={title} onClose={onClose}>
      <form className="dialog__body" onSubmit={start}>
        <h2>{title}</h2>
        <p>
          It reads the same messages as the version that runs, and the results of both are compared. Nothing is written
          to the real table, and the job goes on meanwhile.
        </p>
        <ReadFromSelect label="Read messages from" value={from} onChange={setFrom} past />
        <p className="muted small">
          A shorter time is faster. Take one that is longer than the time windows in the query.
        </p>
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--primary" type="submit">
            Start the test
          </button>
        </div>
      </form>
    </Dialog>
  );
}
