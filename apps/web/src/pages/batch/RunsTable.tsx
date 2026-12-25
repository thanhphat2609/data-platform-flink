import { Link } from "react-router-dom";
import type { BatchJob } from "../../api";
import { StatusBadge } from "../../components/StatusBadge";
import { ago, duration, exact } from "../../format";
import { inZone } from "./schedule";

export function RunsTable({ job }: { job: BatchJob }) {
  if (!job.runs.length) return <p className="muted">It has not run yet. Press Run now to try it.</p>;
  return (
    <div className="table-scroll">
      <table className="table">
        <thead>
          <tr>
            <th>Status</th>
            <th>Period</th>
            <th>Started</th>
            <th>Took</th>
            <th>Version</th>
            <th>Started by</th>
          </tr>
        </thead>
        <tbody>
          {job.runs.map((run) => (
            <tr key={run.id}>
              <td>
                <StatusBadge status={run.status} />
              </td>
              <td className="nowrap">
                <Link to={`/batch/${job.id}/runs/${run.id}`}>
                  {inZone(run.period_start, job.time_zone)} to {inZone(run.period_end, job.time_zone)}
                </Link>
              </td>
              <td className="nowrap" title={run.started_at ? exact(run.started_at) : undefined}>
                {run.started_at && ago(run.started_at)}
              </td>
              <td className="nowrap">{run.started_at && duration(run.started_at, run.ended_at)}</td>
              <td>{run.version}</td>
              <td className="muted">{run.started_by}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
