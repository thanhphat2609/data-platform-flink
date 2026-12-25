import { useState } from "react";
import { Link } from "react-router-dom";
import type { Job } from "../../api";
import { ReviewState } from "../../components/ReviewState";
import { ago, exact } from "../../format";

interface Props {
  job: Job;
  active: boolean;
  onDeploy?: (version: number) => void;
  onTest?: (version: number) => void;
}

/** Every version with its code. The open one is the newest at first. */
export function Versions({ job, active, onDeploy, onTest }: Props) {
  const [open, setOpen] = useState(job.newest_version.number);
  const version = job.versions.find(({ number }) => number === open) ?? job.newest_version;
  const functions = Object.entries(version.functions);
  const running = active ? job.deployment!.version : null;
  return (
    <div className="versions">
      <ul className="versions__list" aria-label="Versions">
        {job.versions.map(({ number, note, created_at, created_by, ...reviewed }) => (
          <li key={number}>
            <button type="button" aria-pressed={number === version.number} onClick={() => setOpen(number)}>
              <span>
                Version {number}
                {number === running && <span className="muted"> · runs now</span>}
              </span>
              {note && <span>{note}</span>}
              <span className="muted small" title={exact(created_at)}>
                {ago(created_at)} by {created_by}
              </span>
              <ReviewState version={{ number, ...reviewed }} />
            </button>
          </li>
        ))}
      </ul>
      <div className="versions__code">
        <div className="versions__bar">
          <span className="muted small">
            Writes to <code>{version.output}</code>, parallelism {version.parallelism},{" "}
            {version.forget_after_days ? `forgets keys after ${version.forget_after_days} days` : "forgets nothing"}
            {functions.length > 0 && ". Calls "}
            {functions.map(([name, number], index) => (
              <span key={name}>
                {index > 0 && ", "}
                <Link to={`/functions/${name}`}>{name}</Link> (version {number})
              </span>
            ))}
          </span>
          {onTest && (
            <button className="btn btn--ghost" type="button" onClick={() => onTest(version.number)}>
              Test version {version.number}
            </button>
          )}
          {onDeploy && version.review === "approved" && version.number !== running && (
            <button
              className="btn btn--ghost"
              type="button"
              disabled={job.busy}
              onClick={() => onDeploy(version.number)}
            >
              Deploy version {version.number}
            </button>
          )}
        </div>
        <pre>{version.python || version.sql}</pre>
      </div>
    </div>
  );
}
