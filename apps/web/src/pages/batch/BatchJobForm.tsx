import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, type BatchJob, type BatchJobInput } from "../../api";
import { ErrorBanner } from "../../components/states";
import { Field, useLoad } from "../../components/ui";
import { ScheduleFields } from "./ScheduleFields";
import { TasksEditor } from "./TasksEditor";

const NEW: BatchJobInput = {
  name: "",
  description: "",
  cron: "0 6 * * *",
  time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  after_id: null,
  retries: 2,
  retry_minutes: 1,
  max_minutes: 60,
  tasks: [{ name: "first_task", sql: "", output: "", depends_on: [], parallelism: 1, replace: false }],
};

function inputOf(job: BatchJob): BatchJobInput {
  const { name, description, cron, time_zone, after_id, retries, retry_minutes, max_minutes, versions } = job;
  const { tasks } = versions[0];
  return { name, description, cron, time_zone, after_id, retries, retry_minutes, max_minutes, tasks };
}

export function BatchJobForm({ job }: { job?: BatchJob }) {
  const navigate = useNavigate();
  const others = useLoad(api.batchJobs);
  const [form, setForm] = useState<BatchJobInput>(() => (job ? inputOf(job) : NEW));
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const set = (change: Partial<BatchJobInput>) => setForm((now) => ({ ...now, ...change }));

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const incomplete = form.tasks.find((task) => !task.sql.trim() || !task.output);
      if (incomplete) throw new Error(`Task ${incomplete.name} needs SQL, and a table for its results`);
      const saved = job ? await api.changeBatchJob(job.id, form) : await api.createBatchJob(form);
      navigate(`/batch/${saved.id}`);
    } catch (failure) {
      setError(failure);
      setSaving(false);
    }
  };

  const number = (label: string, field: "retries" | "retry_minutes" | "max_minutes", min: number, max: number) => (
    <Field label={label}>
      <input
        type="number"
        min={min}
        max={max}
        value={form[field]}
        onChange={(event) => set({ [field]: Number(event.target.value) })}
        required
      />
    </Field>
  );

  return (
    <form className="job-form" onSubmit={submit}>
      <section className="panel job-form" aria-label="The job">
        <div className="form-grid">
          <Field label="Name">
            <input
              value={form.name}
              onChange={(event) => set({ name: event.target.value })}
              pattern="[A-Za-z0-9][A-Za-z0-9 _.\-]*"
              title="Letters, digits, spaces, - _ and ."
              maxLength={100}
              required
            />
          </Field>
          <Field label="Description" hint="Optional. What it is for">
            <input
              value={form.description}
              onChange={(event) => set({ description: event.target.value })}
              maxLength={500}
            />
          </Field>
        </div>
        <ScheduleFields value={form} others={others.data?.filter(({ id }) => id !== job?.id) ?? []} onChange={set} />
        <details>
          <summary>When a task fails</summary>
          <div className="form-grid job-form__more">
            {number("Try again (times)", "retries", 0, 10)}
            {number("Wait before (minutes)", "retry_minutes", 0, 1440)}
            {number("Stop a task after (minutes)", "max_minutes", 1, 1440)}
          </div>
        </details>
      </section>
      <TasksEditor tasks={form.tasks} zone={form.time_zone} onChange={(tasks) => set({ tasks })} />
      <ErrorBanner error={error ?? others.error} />
      <div className="form-actions">
        <button className="btn btn--primary" type="submit" disabled={saving}>
          {saving ? "Checking with Flink…" : "Save"}
        </button>
        <button className="btn btn--secondary" type="button" onClick={() => navigate(-1)}>
          Cancel
        </button>
      </div>
    </form>
  );
}
