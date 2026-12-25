import { Plus, SquareFunction, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type FunctionLine } from "../../api";
import { useMay } from "../../auth";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { Empty, ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, exact } from "../../format";

const addFunction = (
  <Link className="btn btn--primary" to="/functions/new">
    <Plus size={14} aria-hidden="true" />
    New function
  </Link>
);

export function FunctionsPage() {
  const may = useMay();
  const add = may.build && addFunction;
  const { data, error, reload } = useLoad(api.functions);
  const [deleting, setDeleting] = useState<FunctionLine | null>(null);
  return (
    <>
      <PageHeader title="Functions">{data && data.length > 0 && add}</PageHeader>
      <p className="lead">
        Python for what SQL cannot do. Write a function once, and everybody can call it in the SQL of their jobs.
      </p>
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {!data && !error && <Loading what="functions" />}
      {data?.length === 0 && (
        <Empty icon={SquareFunction} title="No functions yet" action={add}>
          For example, one that finds the district in an address. You can try it before you save it.
        </Empty>
      )}
      {data && data.length > 0 && (
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Newest version</th>
                <th>Team</th>
                <th>Changed</th>
                <th>
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.map((one) => (
                <tr key={one.name}>
                  <td>
                    <Link to={`/functions/${one.name}`}>{one.name}</Link>
                    {one.description && <div className="muted small">{one.description}</div>}
                  </td>
                  <td>{one.newest_version.number}</td>
                  <td className="nowrap">{one.team}</td>
                  <td
                    className="nowrap"
                    title={`${exact(one.newest_version.created_at)}, by ${one.newest_version.created_by}`}
                  >
                    {ago(one.newest_version.created_at)}
                  </td>
                  <td className="cell-actions">
                    {may.change(one) && (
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
      {deleting && (
        <ConfirmDelete
          what={deleting.name}
          onDelete={() => api.deleteFunction(deleting.name).then(reload)}
          onClose={() => setDeleting(null)}
        >
          All its versions go too. A function that a job calls cannot be deleted.
        </ConfirmDelete>
      )}
    </>
  );
}
