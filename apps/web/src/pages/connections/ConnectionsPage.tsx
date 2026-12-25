import { Database, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, type Connection } from "../../api";
import { useMay } from "../../auth";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { ConnectionDialog } from "./ConnectionDialog";
import { KINDS } from "./kinds";

export function ConnectionsPage() {
  const { admin } = useMay();
  const { data, error, reload } = useLoad(api.connections);
  const [editing, setEditing] = useState<Connection | "new" | null>(null);
  const [deleting, setDeleting] = useState<Connection | null>(null);
  const add = admin && (
    <button className="btn btn--primary" type="button" onClick={() => setEditing("new")}>
      <Plus size={14} aria-hidden="true" />
      Add a connection
    </button>
  );
  return (
    <>
      <PageHeader title="Connections">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">
        Databases that jobs read from and write to. Kafka is not needed in between. After you add one, its tables can be
        added under Tables.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="connections" />}
      {data?.length === 0 && (
        <Empty icon={Database} title="No connections yet" action={add}>
          {admin
            ? "You need the address of a MySQL or SQL Server database, and a user who may read it."
            : "An admin can add one."}
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Kind</th>
                <th>Server</th>
                <th>Database</th>
                <th>User</th>
                <th>
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.map((one) => (
                <tr key={one.id}>
                  <td>
                    {admin ? (
                      <button className="link" type="button" onClick={() => setEditing(one)}>
                        {one.name}
                      </button>
                    ) : (
                      one.name
                    )}
                  </td>
                  <td>
                    {KINDS[one.kind].label}
                    {one.follow && <div className="muted small">Follows changes</div>}
                  </td>
                  <td>
                    <code>
                      {one.host}:{one.port}
                    </code>
                  </td>
                  <td>
                    <code>{one.database}</code>
                  </td>
                  <td>{one.username}</td>
                  <td className="cell-actions">
                    {admin && (
                      <button
                        className="btn btn--icon"
                        type="button"
                        aria-label={`Delete ${one.name}`}
                        title="Delete"
                        onClick={() => setDeleting(one)}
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
      {editing && (
        <ConnectionDialog
          connection={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            void reload();
          }}
        />
      )}
      {deleting && (
        <ConfirmDelete
          what={deleting.name}
          onDelete={() => api.deleteConnection(deleting.id).then(reload)}
          onClose={() => setDeleting(null)}
        >
          The platform forgets the address and the password. Nothing in the database changes.
        </ConfirmDelete>
      )}
    </>
  );
}
