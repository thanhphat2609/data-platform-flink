import { ArrowLeft, Pencil, Rocket, Square, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader } from "../../components/ui";
import { DeployDialog } from "./DeployDialog";
import { Deployments } from "./Deployments";
import { JobFacts } from "./JobFacts";
import { JobLog } from "./JobLog";
import { useJob } from "./useJob";
import { Versions } from "./Versions";

const TABS = ["Versions", "Deployments", "Log"] as const;

export function JobPage() {
  const id = useParams().id!;
  const navigate = useNavigate();
  const { job, error, reload, failure, active, deploy, stop } = useJob(id);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Versions");
  const [deploying, setDeploying] = useState<number | null>(null); // the version in the dialog
  const [deleting, setDeleting] = useState(false);

  if (!job) return error ? <ErrorBanner error={error} onRetry={() => void reload()} /> : <Loading what="the job" />;
  const { deployment, busy } = job;
  return (
    <>
      <Link className="back" to="/jobs">
        <ArrowLeft size={14} aria-hidden="true" />
        Streaming jobs
      </Link>
      <PageHeader title={job.name}>
        <Link className="btn btn--secondary" to={`/jobs/${id}/edit`}>
          <Pencil size={14} aria-hidden="true" />
          Edit
        </Link>
        {active ? (
          <button
            className="btn btn--secondary"
            type="button"
            disabled={busy || !deployment?.flink_job_id}
            title="Saves its state first, so that it can go on later"
            onClick={() => void stop()}
          >
            <Square size={14} aria-hidden="true" />
            Stop
          </button>
        ) : (
          <button className="btn btn--secondary" type="button" disabled={busy} onClick={() => setDeleting(true)}>
            <Trash2 size={14} aria-hidden="true" />
            Delete
          </button>
        )}
        <button
          className="btn btn--primary"
          type="button"
          disabled={busy}
          onClick={() => setDeploying(job.newest_version.number)}
        >
          <Rocket size={14} aria-hidden="true" />
          Deploy
        </button>
      </PageHeader>
      {job.description && <p className="lead">{job.description}</p>}
      <ErrorBanner error={failure ?? error} />
      <div className="job-status" role="status">
        {deployment ? <StatusBadge status={deployment.status} /> : <span className="muted">Not deployed yet</span>}
        {deployment?.note && <span>{deployment.note}</span>}
      </div>
      <JobFacts job={job} />
      <div className="tabs tabs--page" role="tablist" aria-label="About this job">
        {TABS.map((name) => (
          <button
            key={name}
            id={`tab-${name}`}
            className="tabs__tab"
            type="button"
            role="tab"
            aria-selected={tab === name}
            aria-controls="tab-panel"
            onClick={() => setTab(name)}
          >
            {name}
          </button>
        ))}
      </div>
      <div id="tab-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {tab === "Versions" && <Versions job={job} active={active} onDeploy={setDeploying} />}
        {tab === "Deployments" && <Deployments deployments={job.deployments} />}
        {tab === "Log" && <JobLog key={deployment?.id} load={() => api.jobLog(id)} />}
      </div>
      {deploying !== null && (
        <DeployDialog
          job={job}
          version={deploying}
          active={active}
          onClose={() => setDeploying(null)}
          onDeploy={(input) => {
            setDeploying(null);
            void deploy(input);
          }}
        />
      )}
      {deleting && (
        <ConfirmDelete
          what={job.name}
          onDelete={() => api.deleteJob(id).then(() => navigate("/jobs"))}
          onClose={() => setDeleting(false)}
        >
          Its versions, history and saved state can not be used any more. The table with the results stays.
        </ConfirmDelete>
      )}
    </>
  );
}
