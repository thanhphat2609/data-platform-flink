import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type Code, type Job, type VersionInput } from "../../api";
import { CodeEditor } from "../../components/CodeEditor";
import { ErrorBanner } from "../../components/states";
import { Field, useLoad } from "../../components/ui";
import { useNames } from "../functions/useNames";
import { OutputSelect } from "./OutputSelect";

const FORGET = [
  { days: 0, label: "Never" },
  { days: 1, label: "1 day" },
  { days: 7, label: "7 days" },
  { days: 30, label: "30 days" },
  { days: 90, label: "90 days" },
];

const PYTHON = `from pyflink.table import Table, TableEnvironment
from pyflink.table.expressions import col


def job(t_env: TableEnvironment) -> Table:
    orders = t_env.from_path("orders")
    return orders.where(col("amount") > 100).select(col("order_id"), col("city"), col("amount"))
`;

export function JobForm({ job, start }: { job?: Job; start: VersionInput }) {
  const navigate = useNavigate();
  const tables = useLoad(api.tables);
  const [form, setForm] = useState<VersionInput>({ ...start, note: "" });
  const [language, setLanguage] = useState<keyof Code>(start.python ? "python" : "sql");
  const [texts, setTexts] = useState<Code>({ sql: start.sql, python: start.python || PYTHON });
  const code: Code = { sql: "", python: "", [language]: texts[language] };
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const set = (change: Partial<VersionInput>) => setForm((now) => ({ ...now, ...change }));
  const names = useNames(tables.data);

  /** Needs the table for the results: Flink also checks that the columns fit it. */
  const check = async () => (form.output ? (await api.checkJob(code, form.output)).problem : null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const version = { ...form, ...code };
    try {
      const saved = job
        ? await api.addVersion(job.id, version)
        : await api.createJob({ ...version, name, description });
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
      {!job && (
        <fieldset className="choices choices--row">
          <legend>Write it in</legend>
          {(["sql", "python"] as const).map((value) => (
            <label key={value}>
              <input type="radio" name="language" checked={language === value} onChange={() => setLanguage(value)} />
              {value === "sql" ? "SQL" : "Python"}
            </label>
          ))}
        </fieldset>
      )}
      <div className="job-form__code">
        <CodeEditor
          key={language}
          label={language === "sql" ? "SQL of the job" : "Python of the job"}
          initial={texts[language]}
          names={language === "sql" ? names : undefined}
          onChange={(text) => setTexts((now) => ({ ...now, [language]: text }))}
          check={check}
        />
      </div>
      <p className="muted small">
        {language === "sql" ? (
          <>
            One SELECT. It can call your <Link to="/functions">Python functions</Link>.
          </>
        ) : (
          <>
            <code>job</code> gets the tables of the platform and returns one table. The platform writes its rows to the
            table that you choose below. SQL works here too: <code>t_env.sql_query("SELECT …")</code>.
          </>
        )}
      </p>
      <div className="form-grid">
        <OutputSelect
          value={form.output}
          onChange={(output) => set({ output })}
          tables={tables}
          plan={() => api.planJob(code)}
        />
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
        <button className="btn btn--primary" type="submit" disabled={saving || !code[language].trim()}>
          {saving ? "Checking with Flink…" : job ? "Save version" : "Save job"}
        </button>
        <button className="btn btn--secondary" type="button" onClick={() => navigate(-1)}>
          Cancel
        </button>
      </div>
    </form>
  );
}
