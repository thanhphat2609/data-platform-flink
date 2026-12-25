import { Waves } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type LakeTable } from "../../api";
import { useMay } from "../../auth";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, bytes, exact } from "../../format";
import { FilesDialog } from "./FilesDialog";
import { WORK } from "./work";

const count = (value: number) => value.toLocaleString("en");

/** How the files of each table are doing. The platform looks after them by itself; this shows that it does. */
export function LakePage() {
  const may = useMay();
  const { data, error, reload } = useLoad(api.lake, 5000);
  const [open, setOpen] = useState<string | null>(null);
  const table = data?.find((one) => one.id === open);
  return (
    <>
      <PageHeader title="Lake" />
      <p className="lead">
        The files of the tables in the lake. Small files are merged and old ones deleted without anybody asking, but
        only when it pays off. Jobs go on meanwhile.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="the lake" />}
      {data?.length === 0 && (
        <Empty icon={Waves} title="The lake has no tables yet" action={<Link to="/ingestion">Ingestion</Link>}>
          Copy a source into the lake, or let a job write its results there.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Table</th>
                <th className="number">Size</th>
                <th className="number">Files</th>
                <th className="number">Average file</th>
                <th className="number">Versions</th>
                <th>Last work</th>
                <th>Team</th>
              </tr>
            </thead>
            <tbody>
              {data.map((one) => (
                <tr key={one.id}>
                  <td>
                    <button className="link" type="button" onClick={() => setOpen(one.id)}>
                      {one.name}
                    </button>
                    {one.description && <div className="muted small">{one.description}</div>}
                  </td>
                  <Size table={one} />
                  <td className="nowrap">
                    <LastWork table={one} />
                  </td>
                  <td className="nowrap">{one.team}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {table && <FilesDialog table={table} mine={may.change(table)} onClose={() => setOpen(null)} />}
    </>
  );
}

function Size({ table: { size, measured_at } }: { table: LakeTable }) {
  if (!size || !measured_at) {
    return (
      <td className="muted" colSpan={4}>
        Not measured yet
      </td>
    );
  }
  const measured = `Measured ${exact(measured_at)}`;
  return (
    <>
      <td className="number" title={measured}>
        {bytes(size.bytes)}
      </td>
      <td className="number" title={measured}>
        {count(size.files + size.delete_files)}
      </td>
      <td className="number" title={measured}>
        {size.files ? bytes(size.bytes / (size.files + size.delete_files)) : "–"}
      </td>
      <td className="number" title={measured}>
        {count(size.versions)}
      </td>
    </>
  );
}

function LastWork({ table: { last_run } }: { table: LakeTable }) {
  if (!last_run) return <span className="muted">Nothing needed yet</span>;
  if (last_run.status === "succeeded" && last_run.ended_at) {
    return (
      <span title={exact(last_run.ended_at)}>
        {WORK[last_run.action].name} {ago(last_run.ended_at)}
      </span>
    );
  }
  return (
    <span title={last_run.note}>
      <StatusBadge status={last_run.status} /> <span className="muted">{WORK[last_run.action].button}</span>
    </span>
  );
}
