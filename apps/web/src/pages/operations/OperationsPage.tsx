import { CheckCircle2 } from "lucide-react";
import { Link } from "react-router-dom";
import { api, type Cluster } from "../../api";
import { ErrorBanner } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, exact, plural } from "../../format";
import { JobSizes } from "./JobSizes";

/** Is everything all right? If not: what, whose, and where to look. */
export function OperationsPage() {
  const trouble = useLoad(api.trouble, 10_000);
  const alerts = useLoad(api.alerts, 10_000);
  return (
    <>
      <PageHeader title="Operations" />
      <div className="clusters">
        <ClusterCard name="Live cluster" use="Queries in worksheets" load={api.liveCluster} />
        <ClusterCard name="Jobs cluster" use="Streaming and batch jobs" load={api.jobsCluster} />
        <ClusterCard name="Python cluster" use="Jobs with Python in them" load={api.pythonCluster} />
      </div>
      <ErrorBanner error={trouble.error ?? alerts.error} />
      <h2>Needs attention</h2>
      {trouble.data?.length === 0 && (
        <p className="all-well">
          <CheckCircle2 size={16} aria-hidden="true" />
          No job has a problem.
        </p>
      )}
      {trouble.data && trouble.data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Job</th>
                <th>Team</th>
                <th>Problem</th>
              </tr>
            </thead>
            <tbody>
              {trouble.data.map(({ name, team, page, status, note }) => (
                <tr key={page}>
                  <td>
                    <StatusBadge status={status} />
                  </td>
                  <td>
                    <Link to={page}>{name}</Link>
                  </td>
                  <td className="nowrap">{team}</td>
                  <td>{note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <JobSizes />
      <h2>Alerts</h2>
      {alerts.data?.length === 0 && <p className="muted">None yet. A job that fails is written down here.</p>}
      {alerts.data && alerts.data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>When</th>
                <th>Team</th>
                <th>What</th>
              </tr>
            </thead>
            <tbody>
              {alerts.data.map(({ id, at, team, text, page, problem }) => (
                <tr key={id}>
                  <td className="nowrap" title={exact(at)}>
                    {ago(at)}
                  </td>
                  <td className="nowrap">{team}</td>
                  <td>
                    <Link to={page}>{text}</Link>
                    {problem && <div className="small muted">Not sent everywhere. {problem}</div>}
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

function ClusterCard({ name, use, load }: { name: string; use: string; load: () => Promise<Cluster> }) {
  const { data, error } = useLoad(load, 5000);
  const used = data ? data.slots - data.free_slots : 0;
  return (
    <section className="panel cluster" aria-label={name}>
      <h2>{name}</h2>
      <p className="muted small">{use}</p>
      {error ? (
        <p className="cluster__error">Does not answer</p>
      ) : (
        data && (
          <>
            <p>
              <b className="cluster__number">{used}</b> of {plural(data.slots, "slot")} used, on{" "}
              {plural(data.workers, "worker")}
            </p>
            <meter
              min={0}
              max={Math.max(1, data.slots)}
              value={used}
              aria-label={`${name}: ${used} of ${data.slots} slots used`}
            />
            {data.free_slots === 0 && <p className="small">Full: nothing more can start. Add a worker.</p>}
          </>
        )
      )}
    </section>
  );
}
