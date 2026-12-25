import { useState } from "react";
import { api, type LakeTable, type MaintenanceAction } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ErrorBanner } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { useLoad } from "../../components/ui";
import { ago, exact, plural } from "../../format";
import { result, WORK } from "./work";

const ACTIONS = Object.keys(WORK) as MaintenanceAction[];

/** The work on the files of one table: what was done, and doing it now. */
export function FilesDialog({ table, mine, onClose }: { table: LakeTable; mine: boolean; onClose: () => void }) {
  const { data, error, reload } = useLoad(() => api.maintenance(table.id), 2000);
  const [problem, setProblem] = useState<unknown>(null);
  const busy = !data || data.some(({ status }) => status === "queued" || status === "running");
  const ask = (action: MaintenanceAction) => {
    setProblem(null);
    api.lookAfter(table.id, action).then(() => void reload(), setProblem);
  };
  const title = `Files of ${table.name}`;
  return (
    <Dialog label={title} onClose={onClose} className="dialog--wide">
      <div className="dialog__body">
        <h2>{title}</h2>
        {table.size && table.size.deletes > 0 && (
          <p>
            {plural(table.size.rows, "stored row")}, of which up to {table.size.deletes.toLocaleString("en")} were
            replaced or deleted.
          </p>
        )}
        <dl className="changes">
          {ACTIONS.map((action) => (
            <div key={action} className="work">
              <div>
                <dt>{WORK[action].button}</dt>
                <dd className="muted">{WORK[action].what}</dd>
              </div>
              {mine && (
                <button
                  className="btn btn--secondary"
                  type="button"
                  aria-label={`${WORK[action].button} now`}
                  disabled={busy}
                  onClick={() => ask(action)}
                >
                  Do it now
                </button>
              )}
            </div>
          ))}
        </dl>
        {!mine && <p className="muted">Only the team {table.team} can start this. The platform does it when needed.</p>}
        <ErrorBanner error={problem ?? error} />
        <h3>Done before</h3>
        {data?.length === 0 && <p className="muted">Nothing yet.</p>}
        {data && data.length > 0 && (
          <div className="table-scroll">
            <table className="table">
              <thead>
                <tr>
                  <th>Status</th>
                  <th>What</th>
                  <th>Result</th>
                  <th>When</th>
                  <th>Asked by</th>
                </tr>
              </thead>
              <tbody>
                {data.map((run) => (
                  <tr key={run.id}>
                    <td>
                      <StatusBadge status={run.status} />
                    </td>
                    <td className="nowrap">{WORK[run.action].button}</td>
                    <td>{result(run)}</td>
                    <td className="nowrap" title={exact(run.created_at)}>
                      {ago(run.created_at)}
                    </td>
                    <td>{run.asked_by ?? "The platform"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </Dialog>
  );
}
