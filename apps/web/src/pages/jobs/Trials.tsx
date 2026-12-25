import { FlaskConical } from "lucide-react";
import { useState } from "react";
import { api, type Trial } from "../../api";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { useLoad } from "../../components/ui";
import { ago, duration, exact } from "../../format";
import { Difference } from "./Difference";

/** The tests of a job. The newest one is open. */
export function Trials({ job, mine }: { job: string; mine: boolean }) {
  const { data, error, reload } = useLoad(() => api.trials(job), 2000);
  const [failure, setFailure] = useState<unknown>(null);
  if (!data) return error ? <ErrorBanner error={error} onRetry={() => void reload()} /> : <Loading what="the tests" />;
  if (!data.length)
    return (
      <Empty icon={FlaskConical} title="No test yet">
        Under Versions, press Test. The version runs beside the job, and you see what would be different.
      </Empty>
    );
  return (
    <>
      <ErrorBanner error={failure ?? error} />
      {data.map((trial, index) => (
        <details key={trial.id} className="panel trial" open={index === 0}>
          <summary>
            <StatusBadge status={trial.status} />
            <b>Version {trial.version}</b>
            <span>{trial.words}</span>
            <span className="muted small trial__when" title={exact(trial.started_at)}>
              {ago(trial.started_at)} by {trial.started_by}, {duration(trial.started_at, trial.ended_at)}
            </span>
          </summary>
          {mine && trial.status === "running" && (
            <button
              className="btn btn--secondary"
              type="button"
              onClick={() => void api.stopTrial(job).then(reload, setFailure)}
            >
              Stop the test
            </button>
          )}
          {trial.ended_at && trial.result && <Outcome trial={trial} />}
        </details>
      ))}
    </>
  );
}

function Outcome({ trial }: { trial: Trial }) {
  return (
    <>
      {trial.state_note && (
        <p>
          <b>{trial.state_fits === false ? "The saved state does not work: " : "Saved state: "}</b>
          {trial.state_note}.
        </p>
      )}
      <Difference result={trial.result!} version={trial.version} against={trial.against} />
    </>
  );
}
