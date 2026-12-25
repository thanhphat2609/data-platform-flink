import { Plus, Table2, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type StreamTable } from "../../api";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, exact } from "../../format";

const add = (
  <Link className="btn btn--primary" to="/tables/new">
    <Plus size={14} aria-hidden="true" />
    Add a table
  </Link>
);

export function TablesPage() {
  const { data, error, reload } = useLoad(api.tables);
  const [deleting, setDeleting] = useState<StreamTable | null>(null);
  return (
    <>
      <PageHeader title="Tables">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">A table gives a Kafka topic names and types, so that everybody can read it with SQL.</p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="tables" />}
      {data?.length === 0 && (
        <Empty icon={Table2} title="No tables yet" action={add}>
          Choose a topic. The columns are filled in from its newest messages.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Kafka topic</th>
                <th className="number">Columns</th>
                <th>Time column</th>
                <th>Changed</th>
                <th>
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.map((table) => (
                <tr key={table.id}>
                  <td>
                    <Link to={`/tables/${table.id}`}>{table.name}</Link>
                    {table.description && <div className="muted small">{table.description}</div>}
                  </td>
                  <td>
                    <code>{table.topic}</code>
                  </td>
                  <td className="number">{table.columns.length}</td>
                  <td>{table.time_column ? <code>{table.time_column}</code> : <span className="muted">none</span>}</td>
                  <td className="nowrap" title={`${exact(table.updated_at)}. Added by ${table.created_by}`}>
                    {ago(table.updated_at)}
                  </td>
                  <td className="cell-actions">
                    <button
                      className="btn btn--icon"
                      type="button"
                      aria-label={`Delete ${table.name}`}
                      title="Delete"
                      onClick={() => setDeleting(table)}
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {deleting && (
        <ConfirmDelete
          what={deleting.name}
          onDelete={() => api.deleteTable(deleting.id).then(reload)}
          onClose={() => setDeleting(null)}
        >
          Queries that use this table stop working. The Kafka topic and its messages stay.
        </ConfirmDelete>
      )}
    </>
  );
}
