import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, type Person } from "../../api";
import { useAuth } from "../../auth";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { PersonDialog } from "./PersonDialog";
import { ROLES } from "./roles";

export function PeoplePage() {
  const { me } = useAuth();
  const { data, error, reload } = useLoad(api.people);
  const [editing, setEditing] = useState<Person | "new" | null>(null);
  const [deleting, setDeleting] = useState<Person | null>(null);
  return (
    <>
      <PageHeader title="People">
        <button className="btn btn--primary" type="button" onClick={() => setEditing("new")}>
          <Plus size={14} aria-hidden="true" />
          Add a person
        </button>
      </PageHeader>
      <p className="lead">
        Everybody can look at everything. A person changes only the tables and jobs of their own team; an admin, those
        of all teams.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="people" />}
      {data && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Team</th>
                <th>Role</th>
                <th>
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.map((one) => (
                <tr key={one.id}>
                  <td>
                    <button className="link" type="button" onClick={() => setEditing(one)}>
                      {one.name}
                    </button>
                    {one.id === me.id && <span className="muted"> (you)</span>}
                  </td>
                  <td>{one.email}</td>
                  <td>{one.team}</td>
                  <td title={ROLES[one.role].may}>{ROLES[one.role].label}</td>
                  <td className="cell-actions">
                    {one.id !== me.id && (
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
        <PersonDialog
          person={editing === "new" ? undefined : editing}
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
          onDelete={() => api.deletePerson(deleting.id).then(reload)}
          onClose={() => setDeleting(null)}
        >
          This person is signed out now, and the worksheets are deleted. Tables and jobs stay with the team.
        </ConfirmDelete>
      )}
    </>
  );
}
