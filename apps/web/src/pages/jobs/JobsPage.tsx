import { Plus, Workflow } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import { useMay } from "../../auth";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, exact } from "../../format";

const addJob = (
  <Link className="btn btn--primary" to="/jobs/new">
    <Plus size={14} aria-hidden="true" />
    New job
  </Link>
);

export function JobsPage() {
  const add = useMay().build && addJob;
  const { data, error, reload } = useLoad(api.jobs, 5000);
  return (
    <>
      <PageHeader title="Streaming jobs">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">A job runs its query all the time and writes the results into a table.</p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="jobs" />}
      {data?.length === 0 && (
        <Empty icon={Workflow} title="No jobs yet" action={add}>
          Try your query in a worksheet first. When it gives the right rows, press <b>Save as job</b>.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Name</th>
                <th>Version</th>
                <th>Writes to</th>
                <th>Since</th>
                <th>Team</th>
              </tr>
            </thead>
            <tbody>
              {data.map(({ id, name, description, team, created_by, newest_version, deployment }) => (
                <tr key={id}>
                  <td title={deployment?.note}>
                    {deployment ? (
                      <StatusBadge status={deployment.status} />
                    ) : (
                      <span className="muted">Not deployed</span>
                    )}
                  </td>
                  <td>
                    <Link to={`/jobs/${id}`}>{name}</Link>
                    {description && <div className="muted small">{description}</div>}
                  </td>
                  <td className="nowrap">
                    {deployment?.version ?? newest_version.number}
                    {deployment && deployment.version !== newest_version.number && (
                      <span className="muted"> (newest is {newest_version.number})</span>
                    )}
                  </td>
                  <td>
                    <code>{newest_version.output}</code>
                  </td>
                  <td className="nowrap" title={deployment ? exact(deployment.started_at) : undefined}>
                    {deployment && ago(deployment.ended_at ?? deployment.started_at)}
                  </td>
                  <td className="nowrap" title={`Made by ${created_by}`}>
                    {team}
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
