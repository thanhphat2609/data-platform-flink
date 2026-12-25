import { ArrowLeft, Ban, RotateCcw } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type Run } from "../../api";
import { useMay } from "../../auth";
import { ErrorBanner, Loading } from "../../components/states";
import { StatusBadge } from "../../components/StatusBadge";
import { PageHeader, useLoad } from "../../components/ui";
import { duration } from "../../format";
import { JobLog } from "../jobs/JobLog";
import { inZone } from "./schedule";
import { TaskGraph } from "./TaskGraph";

/** One run: the graph with the status of each task, and what the chosen task did. */
export function RunPage() {
  const id = useParams().id!;
  const [load] = useState(() => () => api.batchRun(id));
  const { data: run, error, reload } = useLoad(load, 2000);
  const may = useMay();
  const [failure, setFailure] = useState<unknown>(null);
  const [chosen, setChosen] = useState("");

  if (!run) return error ? <ErrorBanner error={error} onRetry={() => void reload()} /> : <Loading what="the run" />;
  const act = (action: (id: string) => Promise<Run>) => {
    setFailure(null);
    action(id).then(reload).catch(setFailure);
  };
  const doing = Object.fromEntries(run.task_runs.map((one) => [one.name, one]));
  // Until somebody chooses: the task that failed, or the one that runs.
  const interesting = run.task_runs.find(({ status }) => status === "failed" || status === "running");
  const task = run.tasks.find(({ name }) => name === (chosen || interesting?.name)) ?? run.tasks[0];
  const now = doing[task.name];
  return (
    <>
      <Link className="back" to={`/batch/${run.job_id}`}>
        <ArrowLeft size={14} aria-hidden="true" />
        {run.job_name}
      </Link>
      <PageHeader title={`Run of ${run.job_name}`}>
        {!may.change(run) ? null : run.status === "queued" || run.status === "running" ? (
          <button className="btn btn--secondary" type="button" onClick={() => act(api.cancelRun)}>
            <Ban size={14} aria-hidden="true" />
            Cancel
          </button>
        ) : (
          run.status !== "succeeded" && (
            <button
              className="btn btn--primary"
              type="button"
              title="Only the tasks that did not succeed"
              onClick={() => act(api.runAgain)}
            >
              <RotateCcw size={14} aria-hidden="true" />
              Go on from here
            </button>
          )
        )}
      </PageHeader>
      <ErrorBanner error={failure ?? error} />
      <div className="job-status" role="status">
        <StatusBadge status={run.status} />
        <span className="muted">
          {inZone(run.period_start, run.time_zone)} to {inZone(run.period_end, run.time_zone)} ({run.time_zone}),
          version {run.version}, started by {run.started_by}
        </span>
      </div>
      <TaskGraph
        tasks={run.tasks}
        chosen={task.name}
        onChoose={setChosen}
        detail={({ name }) => <StatusBadge status={doing[name].status} />}
      />
      <h2>{task.name}</h2>
      <p className="muted">
        {now.note && <strong className="task-note">{now.note}</strong>}
        {task.replace ? "Replaces all rows of" : "Writes to"} <code>{task.output}</code>
        {now.attempt > 0 && `, attempt ${now.attempt}`}
        {now.started_at && `, ${now.status === "running" ? "since" : "took"} ${duration(now.started_at, now.ended_at)}`}
      </p>
      <pre className="task-sql" aria-label={`SQL of ${task.name}`}>
        {task.sql}
      </pre>
      <h3>Log</h3>
      <JobLog key={`${task.name} ${now.attempt}`} load={() => api.taskLog(id, task.name)} />
    </>
  );
}
