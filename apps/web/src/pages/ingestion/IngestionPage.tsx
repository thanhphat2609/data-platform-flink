import { Import, Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type Ingestion } from "../../api";
import { useMay } from "../../auth";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader, useLoad } from "../../components/ui";
import { ChangesDialog } from "./ChangesDialog";

const addIngestion = (
  <Link className="btn btn--primary" to="/ingestion/new">
    <Plus size={14} aria-hidden="true" />
    New ingestion
  </Link>
);

export function IngestionPage() {
  const may = useMay();
  const add = may.build && addIngestion;
  const { data, error, reload } = useLoad(api.ingestions, 5000);
  const [looking, setLooking] = useState<Ingestion | null>(null);
  return (
    <>
      <PageHeader title="Ingestion">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">
        Copies a Kafka topic or a table of a database into a table of the lake, and keeps it up to date. When a source
        changes so that the copy would be wrong, the copy is paused and its team is told.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="ingestions" />}
      {data?.length === 0 && (
        <Empty icon={Import} title="Nothing is copied yet" action={add}>
          Choose a source. The platform makes the table and writes the job for you.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Table in the lake</th>
                <th>Copied from</th>
                <th>Source</th>
                <th>Job</th>
                <th>Team</th>
              </tr>
            </thead>
            <tbody>
              {data.map((one) => (
                <tr key={one.job.id}>
                  <td title={one.job.deployment?.note}>
                    {one.job.deployment ? (
                      <StatusBadge status={one.job.deployment.status} />
                    ) : (
                      <span className="muted">Not deployed</span>
                    )}
                  </td>
                  <td>
                    <code>{one.table}</code>
                    {one.job.description && <div className="muted small">{one.job.description}</div>}
                  </td>
                  <td>
                    <code>{one.source}</code>
                    <div className="muted small">{one.connection ?? "Kafka"}</div>
                  </td>
                  <td>
                    {one.changes.length > 0 ? (
                      <button className="link" type="button" onClick={() => setLooking(one)}>
                        Has changed
                      </button>
                    ) : (
                      <span className="muted">As before</span>
                    )}
                  </td>
                  <td>
                    <Link to={`/jobs/${one.job.id}`}>{one.job.name}</Link>
                  </td>
                  <td className="nowrap">{one.job.team}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {looking && <ChangesDialog ingestion={looking} mine={may.change(looking.job)} onClose={() => setLooking(null)} />}
    </>
  );
}
