import { ArrowLeft } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type TableInput } from "../../api";
import { ErrorBanner } from "../../components/states";
import { Field, PageHeader } from "../../components/ui";
import { ColumnsEditor } from "../tables/ColumnsEditor";
import { DatabasePicker } from "../tables/DatabasePicker";
import { KeyPicker } from "../tables/KeyPicker";
import { asName, NEW_TABLE } from "../tables/newTable";
import { TopicPicker } from "../tables/TopicPicker";

const LONGEST = 56; // the API makes a second name from it

/** Copy a topic or a table into the lake: choose it, look at the columns, done. */
export function IngestionForm() {
  const navigate = useNavigate();
  const [form, setForm] = useState<TableInput>(NEW_TABLE);
  const [source, setSource] = useState<"database" | "topic">("database");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const set = (change: Partial<TableInput>) => setForm((now) => ({ ...now, ...change }));
  const found = (change: Partial<TableInput>, name: string) =>
    set({ ...change, time_column: null, ...(name && { name: `lake_${asName(name)}`.slice(0, LONGEST) }) });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const names = new Set(form.columns.map((column) => column.name));
    try {
      const made = await api.createIngestion({
        ...form,
        key_columns: form.key_columns.filter((name) => names.has(name)),
      });
      navigate(`/jobs/${made.job.id}`);
    } catch (failure) {
      setError(failure);
      setSaving(false);
    }
  };

  return (
    <>
      <Link className="back" to="/ingestion">
        <ArrowLeft size={14} aria-hidden="true" />
        Ingestion
      </Link>
      <PageHeader title="New ingestion" />
      <form className="panel table-form" onSubmit={submit}>
        <fieldset className="choices choices--row">
          <legend>What do you want to copy?</legend>
          {(["database", "topic"] as const).map((value) => (
            <label key={value}>
              <input
                type="radio"
                name="source"
                checked={source === value}
                onChange={() => {
                  setSource(value);
                  setForm(NEW_TABLE);
                }}
              />
              {value === "database" ? "A table of a database" : "A Kafka topic"}
            </label>
          ))}
        </fieldset>
        {source === "topic" ? (
          <TopicPicker topic={form.topic} onChange={found} />
        ) : (
          <DatabasePicker connection={form.connection_id} table={form.database_table} onChange={found} />
        )}
        {form.columns.length > 0 && (
          <>
            <div className="form-grid">
              <Field label="Name of the new table" hint="In the lake. Used in SQL: FROM name">
                <input
                  className="mono"
                  value={form.name}
                  onChange={(event) => set({ name: event.target.value })}
                  pattern="[a-z][a-z0-9_]*"
                  title="Start with a small letter; then small letters, digits and _"
                  maxLength={LONGEST}
                  required
                />
              </Field>
              <Field label="Description" hint="Optional. Helps others to find it">
                <input
                  value={form.description}
                  onChange={(event) => set({ description: event.target.value })}
                  maxLength={500}
                />
              </Field>
            </div>
            <ColumnsEditor columns={form.columns} onChange={(columns) => set({ columns })} />
            {source === "topic" ? (
              <KeyPicker
                columns={form.columns}
                chosen={form.key_columns}
                onChange={(key_columns) => set({ key_columns })}
                hint="With a key, a new message replaces the row of that key. Without one, every message is a row."
              />
            ) : (
              <p className="muted small">
                Key: <code>{form.key_columns.join(", ") || "none"}</code>. First all rows are copied. Then every new,
                changed and deleted row follows within a minute.
              </p>
            )}
          </>
        )}
        <ErrorBanner error={error} />
        <div className="form-actions">
          <button className="btn btn--primary" type="submit" disabled={saving || !form.columns.length}>
            {saving ? "Making the table and the job…" : "Create"}
          </button>
          <button className="btn btn--secondary" type="button" onClick={() => navigate("/ingestion")}>
            Cancel
          </button>
        </div>
      </form>
    </>
  );
}
