import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { api, type VersionInput } from "../../api";
import { ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { JobForm } from "./JobForm";

/** Make a job, or a new version of one. */
export function JobFormPage() {
  const { id } = useParams();
  const fromWorksheet = (useLocation().state as { sql?: string } | null)?.sql ?? "";
  const better = Number(useSearchParams()[0].get("parallelism")); // from the advice about its size
  const [load] = useState(() => () => (id ? api.job(id) : Promise.resolve(null)));
  const { data: job, error, reload } = useLoad(load);
  const empty: VersionInput = {
    sql: fromWorksheet,
    python: "",
    output: "",
    parallelism: 1,
    forget_after_days: 0,
    note: "",
  };
  const start = job?.newest_version ?? empty;
  return (
    <>
      <Link className="back" to={id ? `/jobs/${id}` : "/jobs"}>
        <ArrowLeft size={14} aria-hidden="true" />
        {job?.name ?? "Streaming jobs"}
      </Link>
      <PageHeader title={id ? `New version of ${job?.name ?? "the job"}` : "New streaming job"} />
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {id && !job && !error && <Loading what="the job" />}
      {(!id || job) && <JobForm job={job ?? undefined} start={better ? { ...start, parallelism: better } : start} />}
    </>
  );
}
