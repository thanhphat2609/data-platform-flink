import { Plus, Table2, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type StreamTable } from "../../api";
import { useMay } from "../../auth";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, exact } from "../../format";

const addTable = (
  <Link className="btn btn--primary" to="/tables/new">
    <Plus size={14} aria-hidden="true" />
    Add a table
  </Link>
);

export function TablesPage() {
  const may = useMay();
  const add = may.build && addTable;
  const { data, error, reload } = useLoad(api.tables);
  const connections = useLoad(api.connections);
  const connectionName = (table: StreamTable) =>
    connections.data?.find((connection) => connection.id === table.connection_id)?.name;
  const [deleting, setDeleting] = useState<StreamTable | null>(null);
  return (
    <>
      <PageHeader title="Tables">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">
        Everything that SQL can read: Kafka topics, tables of databases, and tables of the lake, which jobs and
        ingestions fill.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="tables" />}
      {data?.length === 0 && (
        <Empty icon={Table2} title="No tables yet" action={add}>
          Choose a Kafka topic or a table of a database. The columns are filled in for you.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Data</th>
                <th className="number">Columns</th>
                <th>Time column</th>
                <th>Team</th>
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
                    <code>{table.topic ?? table.database_table ?? table.name}</code>
                    <div className="muted small">
                      {table.lake ? "Lake" : table.topic ? "Kafka" : connectionName(table)}
                    </div>
                  </td>
                  <td className="number">{table.columns.length}</td>
                  <td>{table.time_column ? <code>{table.time_column}</code> : <span className="muted">none</span>}</td>
                  <td className="nowrap">{table.team}</td>
                  <td className="nowrap" title={`${exact(table.updated_at)}. Added by ${table.created_by}`}>
                    {ago(table.updated_at)}
                  </td>
                  <td className="cell-actions">
                    {may.change(table) && (
                      <button
                        className="btn btn--icon"
                        type="button"
                        aria-label={`Delete ${table.name}`}
                        title="Delete"
                        onClick={() => setDeleting(table)}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </button>
                    )}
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
          {deleting.lake
            ? "All its rows are deleted from the lake. Nobody can bring them back."
            : "Queries that use this table stop working. The data itself stays."}
        </ConfirmDelete>
      )}
    </>
  );
}
