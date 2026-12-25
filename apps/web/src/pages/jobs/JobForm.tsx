import type { EditorView } from "@codemirror/view";
import { useMemo, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, type Job, type VersionInput } from "../../api";
import { SqlEditor } from "../../components/SqlEditor";
import { ErrorBanner } from "../../components/states";
import { Field, useLoad } from "../../components/ui";
import { NewOutput } from "./NewOutput";

const FORGET = [
  { days: 0, label: "Never" },
  { days: 1, label: "1 day" },
  { days: 7, label: "7 days" },
  { days: 30, label: "30 days" },
  { days: 90, label: "90 days" },
];

export function JobForm({ job, start }: { job?: Job; start: VersionInput }) {
  const navigate = useNavigate();
  const tables = useLoad(api.tables);
  const editor = useRef<EditorView | null>(null);
  const [form, setForm] = useState<VersionInput>({ ...start, note: "" });
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [making, setMaking] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const set = (change: Partial<VersionInput>) => setForm((now) => ({ ...now, ...change }));
  const names = useMemo(
    () => Object.fromEntries((tables.data ?? []).map((t) => [t.name, t.columns.map((column) => column.name)])),
    [tables.data],
  );

  /** With a table for the results, Flink also checks that the columns fit it. */
  const check = async (sql: string) => (await (form.output ? api.checkJob(sql, form.output) : api.check(sql))).problem;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const saved = job ? await api.addVersion(job.id, form) : await api.createJob({ ...form, name, description });
      navigate(`/jobs/${saved.id}`);
    } catch (failure) {
      setError(failure);
      setSaving(false);
    }
  };

  return (
    <form className="panel job-form" onSubmit={submit}>
      {!job && (
        <div className="form-grid">
          <Field label="Name">
            <input value={name} onChange={(event) => setName(event.target.value)} maxLength={100} required />
          </Field>
          <Field label="Description" hint="Optional. What it is for">
            <input value={description} onChange={(event) => setDescription(event.target.value)} maxLength={500} />
          </Field>
        </div>
      )}
      <div className="job-form__sql">
        <SqlEditor
          label="SQL of the job"
          initial={start.sql}
          names={names}
          onChange={(sql) => set({ sql })}
          onRun={() => undefined}
          check={check}
          view={editor}
        />
      </div>
      <div className="form-grid">
        <Field label="Write the results to" hint="Names and types of the columns must fit">
          <select
            value={form.output}
            onChange={(event) => (event.target.value === "+" ? setMaking(true) : set({ output: event.target.value }))}
            required
          >
            <option value="">Choose a table</option>
            <option value="+">New table for these results…</option>
            {tables.data?.map((table) => (
              <option key={table.name} value={table.name}>
                {table.name}
                {table.key_columns.length > 0 && ` (key: ${table.key_columns.join(", ")})`}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Parallelism" hint="How many slots it uses. Start with 1">
          <input
            type="number"
            min={1}
            max={128}
            value={form.parallelism}
            onChange={(event) => set({ parallelism: Number(event.target.value) })}
            required
          />
        </Field>
        <Field label="Forget a key not seen for" hint="Keeps the state small. A forgotten key starts again from zero">
          <select
            value={form.forget_after_days}
            onChange={(event) => set({ forget_after_days: Number(event.target.value) })}
          >
            {FORGET.map(({ days, label }) => (
              <option key={days} value={days}>
                {label}
              </option>
            ))}
          </select>
        </Field>
        {job && (
          <Field label="What changes" hint="Optional. Helps when you look back">
            <input value={form.note} onChange={(event) => set({ note: event.target.value })} maxLength={500} />
          </Field>
        )}
      </div>
      <ErrorBanner error={error ?? tables.error} />
      <div className="form-actions">
        <button className="btn btn--primary" type="submit" disabled={saving || !form.sql.trim()}>
          {saving ? "Checking with Flink…" : job ? "Save version" : "Save job"}
        </button>
        <button className="btn btn--secondary" type="button" onClick={() => navigate(-1)}>
          Cancel
        </button>
      </div>
      {making && (
        <NewOutput
          sql={form.sql}
          onClose={() => setMaking(false)}
          onMade={(output) => {
            void tables.reload().then(() => set({ output }));
            setMaking(false);
          }}
        />
      )}
    </form>
  );
}
