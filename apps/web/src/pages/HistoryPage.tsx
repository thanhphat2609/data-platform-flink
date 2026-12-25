import { Clock3, FileInput } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type HistoryItem } from "../api";
import { Empty, ErrorBanner, Loading } from "../components/states";
import { StatusBadge } from "../components/StatusBadge";
import { PageHeader, useLoad } from "../components/ui";
import { ago, duration, exact } from "../format";

export function HistoryPage() {
  const { data, error, reload } = useLoad(api.history);
  const [failure, setFailure] = useState<unknown>(null);
  const navigate = useNavigate();
  const openAgain = async (item: HistoryItem) => {
    try {
      navigate(`/worksheets/${(await api.createWorksheet(`From ${exact(item.started_at)}`, item.sql)).id}`);
    } catch (problem) {
      setFailure(problem);
    }
  };
  return (
    <>
      <PageHeader title="Query history" />
      <p className="lead">Your last 100 live queries. The rows are not kept.</p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      <ErrorBanner error={failure} />
      {!data && !error && <Loading what="your queries" />}
      {data?.length === 0 && (
        <Empty icon={Clock3} title="No queries yet">
          Every query that you run in a worksheet shows up here.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Status</th>
                <th>Query</th>
                <th className="number">Rows</th>
                <th>Time</th>
                <th>Started</th>
                <th>
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.map((item) => (
                <tr key={item.id}>
                  <td title={item.note}>
                    <StatusBadge status={item.status} />
                  </td>
                  <td>
                    <code className="one-line" title={item.sql}>
                      {item.sql}
                    </code>
                    {item.status === "failed" && <div className="small muted">{item.note}</div>}
                  </td>
                  <td className="number">{item.row_count.toLocaleString("en")}</td>
                  <td className="nowrap">{duration(item.started_at, item.ended_at)}</td>
                  <td className="nowrap" title={exact(item.started_at)}>
                    {ago(item.started_at)}
                  </td>
                  <td className="cell-actions">
                    <button className="btn btn--ghost" type="button" onClick={() => void openAgain(item)}>
                      <FileInput size={14} aria-hidden="true" />
                      Open in a worksheet
                    </button>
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
