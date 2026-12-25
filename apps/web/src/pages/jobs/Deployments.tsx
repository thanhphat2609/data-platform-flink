import type { Deployment } from "../../api";
import { StatusBadge } from "../../components/StatusBadge";
import { ago, duration, exact } from "../../format";

export function Deployments({ deployments }: { deployments: Deployment[] }) {
  if (!deployments.length) return <p className="muted">Not deployed yet. Every deployment is listed here.</p>;
  return (
    <div className="table-scroll">
      <table className="table">
        <thead>
          <tr>
            <th>Status</th>
            <th>Version</th>
            <th>Started</th>
            <th>Ran for</th>
            <th>Started from</th>
            <th>Started by</th>
          </tr>
        </thead>
        <tbody>
          {deployments.map((one) => (
            <tr key={one.id}>
              <td>
                <StatusBadge status={one.status} />
                {one.note && <div className="small muted">{one.note}</div>}
              </td>
              <td>{one.version}</td>
              <td className="nowrap" title={exact(one.started_at)}>
                {ago(one.started_at)}
              </td>
              <td className="nowrap">{duration(one.started_at, one.ended_at)}</td>
              <td>{one.started_from}</td>
              <td className="muted">{one.started_by}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
