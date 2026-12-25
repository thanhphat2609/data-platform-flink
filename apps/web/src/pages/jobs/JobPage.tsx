import { ArrowLeft, Pencil, Rocket, Square, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api";
import { useMay } from "../../auth";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { ReviewState } from "../../components/ReviewState";
import { ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader } from "../../components/ui";
import { DeployDialog } from "./DeployDialog";
import { Deployments } from "./Deployments";
import { JobFacts } from "./JobFacts";
import { JobLog } from "./JobLog";
import { Metrics } from "./Metrics";
import { TestDialog } from "./TestDialog";
import { Trials } from "./Trials";
import { useJob } from "./useJob";
import { Versions } from "./Versions";

const TABS = ["Versions", "Tests", "Metrics", "Deployments", "Log"] as const;

export function JobPage() {
  const id = useParams().id!;
  const navigate = useNavigate();
  const may = useMay();
  const { job, error, reload, failure, active, deploy, stop } = useJob(id);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Versions");
  const [deploying, setDeploying] = useState<number | null>(null); // the version in the dialog
  const [testing, setTesting] = useState<number | null>(null);
  const [deleting, setDeleting] = useState(false);

  if (!job) return error ? <ErrorBanner error={error} onRetry={() => void reload()} /> : <Loading what="the job" />;
  const { deployment, busy } = job;
  const mine = may.change(job);
  const approved = job.versions.find(({ review }) => review === "approved"); // the newest one
  return (
    <>
      <Link className="back" to="/jobs">
        <ArrowLeft size={14} aria-hidden="true" />
        Streaming jobs
      </Link>
      <PageHeader title={job.name}>
        {mine && (
          <>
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
              disabled={busy || !approved}
              title={approved ? undefined : "No version is approved yet"}
              onClick={() => setDeploying(approved!.number)}
            >
              <Rocket size={14} aria-hidden="true" />
              Deploy
            </button>
          </>
        )}
      </PageHeader>
      {job.description && <p className="lead">{job.description}</p>}
      <ErrorBanner error={failure ?? error} />
      <div className="job-status" role="status">
        {deployment ? <StatusBadge status={deployment.status} /> : <span className="muted">Not deployed yet</span>}
        {deployment?.note && <span>{deployment.note}</span>}
        <ReviewState version={job.newest_version} />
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
        {tab === "Versions" && (
          <Versions
            job={job}
            active={active}
            onDeploy={mine ? setDeploying : undefined}
            onTest={mine ? setTesting : undefined}
          />
        )}
        {tab === "Tests" && <Trials job={id} mine={mine} />}
        {tab === "Metrics" && <Metrics job={id} mine={mine} />}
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
      {testing !== null && (
        <TestDialog
          job={job}
          version={testing}
          onClose={() => setTesting(null)}
          onStarted={() => {
            setTesting(null);
            setTab("Tests");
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
