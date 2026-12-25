import { CalendarClock, Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import { useMay } from "../../auth";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, exact } from "../../format";
import { starts } from "./schedule";

const addJob = (
  <Link className="btn btn--primary" to="/batch/new">
    <Plus size={14} aria-hidden="true" />
    New batch job
  </Link>
);

export function BatchJobsPage() {
  const add = useMay().build && addJob;
  const { data, error, reload } = useLoad(api.batchJobs, 5000);
  const name = (id: string) => data?.find((job) => job.id === id)?.name;
  return (
    <>
      <PageHeader title="Batch jobs">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">A batch job runs its tasks one after another, by a schedule, and then it is over.</p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="batch jobs" />}
      {data?.length === 0 && (
        <Empty icon={CalendarClock} title="No batch jobs yet" action={add}>
          For work that is done once an hour or once a day, such as the totals of yesterday.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Last run</th>
                <th>Name</th>
                <th>Starts</th>
                <th>Next</th>
                <th>Team</th>
              </tr>
            </thead>
            <tbody>
              {data.map((job) => (
                <tr key={job.id}>
                  <td className="nowrap">
                    {job.last_run ? (
                      <Link to={`/batch/${job.id}/runs/${job.last_run.id}`} className="plain-link">
                        <StatusBadge status={job.last_run.status} />
                        <span className="muted small" title={exact(job.last_run.created_at)}>
                          {ago(job.last_run.created_at)}
                        </span>
                      </Link>
                    ) : (
                      <span className="muted">Never</span>
                    )}
                  </td>
                  <td>
                    <Link to={`/batch/${job.id}`}>{job.name}</Link>
                    {job.description && <div className="muted small">{job.description}</div>}
                  </td>
                  <td>
                    {starts(job, name)}
                    {job.cron && <div className="muted small">{job.time_zone}</div>}
                  </td>
                  <td className="nowrap" title={job.next_at ? exact(job.next_at) : undefined}>
                    {job.paused ? "Paused" : job.next_at && ago(job.next_at)}
                  </td>
                  <td className="nowrap" title={`Made by ${job.created_by}`}>
                    {job.team}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
