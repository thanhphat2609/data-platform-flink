import { ArrowLeft, Pause, Pencil, Play, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../api";
import { useMay } from "../../auth";
import { ConfirmDelete } from "../../components/ConfirmDelete";
import { ReviewState } from "../../components/ReviewState";
import { ErrorBanner, Loading } from "../../components/states";
import { PageHeader, useLoad } from "../../components/ui";
import { ago, exact } from "../../format";
import { RunDialog } from "./RunDialog";
import { RunsTable } from "./RunsTable";
import { starts } from "./schedule";
import { TaskGraph } from "./TaskGraph";

export function BatchJobPage() {
  const id = useParams().id!;
  const navigate = useNavigate();
  const may = useMay();
  const [load] = useState(() => () => api.batchJob(id));
  const { data: job, error, reload } = useLoad(load, 3000);
  const others = useLoad(api.batchJobs);
  const [failure, setFailure] = useState<unknown>(null);
  const [running, setRunning] = useState(false); // the dialog
  const [deleting, setDeleting] = useState(false);
  const [chosen, setChosen] = useState("");

  if (!job) return error ? <ErrorBanner error={error} onRetry={() => void reload()} /> : <Loading what="the job" />;
  const { tasks, number, created_by, created_at } = job.versions[0];
  const approved = job.versions.find(({ review }) => review === "approved"); // the one that runs
  const task = tasks.find(({ name }) => name === chosen) ?? tasks[0];
  const pause = () => api.pauseBatchJob(id, !job.paused).then(reload).catch(setFailure);
  return (
    <>
      <Link className="back" to="/batch">
        <ArrowLeft size={14} aria-hidden="true" />
        Batch jobs
      </Link>
      <PageHeader title={job.name}>
        {may.change(job) && (
          <>
            <button className="btn btn--secondary" type="button" onClick={() => setDeleting(true)}>
              <Trash2 size={14} aria-hidden="true" />
              Delete
            </button>
            <Link className="btn btn--secondary" to={`/batch/${id}/edit`}>
              <Pencil size={14} aria-hidden="true" />
              Edit
            </Link>
            {(job.cron || job.after_id) && (
              <button
                className="btn btn--secondary"
                type="button"
                title="A paused job does not start by itself"
                onClick={() => void pause()}
              >
                {job.paused ? <Play size={14} aria-hidden="true" /> : <Pause size={14} aria-hidden="true" />}
                {job.paused ? "Resume" : "Pause"}
              </button>
            )}
            <button
              className="btn btn--primary"
              type="button"
              disabled={!approved}
              title={approved ? undefined : "No version is approved yet"}
              onClick={() => setRunning(true)}
            >
              <Play size={14} aria-hidden="true" />
              Run now
            </button>
          </>
        )}
      </PageHeader>
      {job.description && <p className="lead">{job.description}</p>}
      <ErrorBanner error={failure ?? error} />
      <ReviewState version={job.versions[0]}>{approved && ` Until then, version ${approved.number} runs.`}</ReviewState>
      <dl className="facts">
        <div>
          <dt>Starts</dt>
          <dd>{starts(job, (other) => others.data?.find((one) => one.id === other)?.name)}</dd>
        </div>
        <div title={job.next_at ? exact(job.next_at) : undefined}>
          <dt>Next</dt>
          <dd>{job.paused ? "Paused" : job.next_at ? ago(job.next_at) : "—"}</dd>
        </div>
        <div>
          <dt>Time zone</dt>
          <dd>{job.time_zone}</dd>
        </div>
        <div>
          <dt>A failed task</dt>
          <dd>{job.retries ? `is tried ${job.retries + 1} times` : "is not tried again"}</dd>
        </div>
        <div title={exact(created_at)}>
          <dt>Version</dt>
          <dd>
            {number} <span className="muted">by {created_by}</span>
          </dd>
        </div>
      </dl>
      <h2>Tasks</h2>
      <TaskGraph
        tasks={tasks}
        chosen={task.name}
        onChoose={setChosen}
        detail={(one) => <span className="muted small">→ {one.output}</span>}
      />
      <pre className="task-sql" aria-label={`SQL of ${task.name}`}>
        {task.sql}
      </pre>
      <h2>Runs</h2>
      <RunsTable job={job} />
      {running && (
        <RunDialog
          job={job}
          onClose={() => setRunning(false)}
          onStarted={(runs) => (runs.length === 1 ? navigate(`/batch/${id}/runs/${runs[0].id}`) : void reload())}
        />
      )}
      {deleting && (
        <ConfirmDelete
          what={job.name}
          onDelete={() => api.deleteBatchJob(id).then(() => navigate("/batch"))}
          onClose={() => setDeleting(false)}
        >
          Its versions and the history of its runs are deleted. The results that it has written stay.
        </ConfirmDelete>
      )}
    </>
  );
}
