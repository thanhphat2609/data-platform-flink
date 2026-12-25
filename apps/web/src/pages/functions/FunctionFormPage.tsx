import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api";
import { useMay } from "../../auth";
import { ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { FunctionForm } from "./FunctionForm";
import { FunctionVersions } from "./FunctionVersions";

/** Write a function, or change one. */
export function FunctionFormPage() {
  const { name } = useParams();
  const may = useMay();
  const [load] = useState(() => () => (name ? api.function(name) : Promise.resolve(null)));
  const { data, error, reload } = useLoad(load);
  const readOnly = data !== null && !may.change(data);
  return (
    <>
      <Link className="back" to="/functions">
        <ArrowLeft size={14} aria-hidden="true" />
        Functions
      </Link>
      <PageHeader title={name ?? "New function"} />
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {name && !data && !error && <Loading what="the function" />}
      {data && (
        <p className="lead">
          {readOnly && `This function belongs to the team ${data.team}. Only its people can change it. `}
          {data.used_by.length > 0 ? (
            <>
              Called by: {data.used_by.join(", ")}. A job goes on with the version that it was saved with; its next
              version takes the newest one.
            </>
          ) : (
            "No job calls it yet."
          )}
        </p>
      )}
      {(!name || data) && <FunctionForm made={data ?? undefined} readOnly={readOnly} />}
      {data && <FunctionVersions versions={data.versions} />}
    </>
  );
}
