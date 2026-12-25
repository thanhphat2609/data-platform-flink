import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api";
import { ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { BatchJobForm } from "./BatchJobForm";

/** Make a batch job, or change one. */
export function BatchJobFormPage() {
  const { id } = useParams();
  const [load] = useState(() => () => (id ? api.batchJob(id) : Promise.resolve(null)));
  const { data: job, error, reload } = useLoad(load);
  return (
    <>
      <Link className="back" to={id ? `/batch/${id}` : "/batch"}>
        <ArrowLeft size={14} aria-hidden="true" />
        {job?.name ?? "Batch jobs"}
      </Link>
      <PageHeader title={id ? `Change ${job?.name ?? "the batch job"}` : "New batch job"} />
      <ErrorBanner error={error} onRetry={() => void reload()} />
      {id && !job && !error && <Loading what="the batch job" />}
      {(!id || job) && <BatchJobForm job={job ?? undefined} />}
    </>
  );
}
