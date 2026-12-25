import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, type StreamTable, type TableInput } from "../../api";
import { ErrorBanner } from "../../components/states";
import { Field } from "../../components/ui";
import { ColumnsEditor } from "./ColumnsEditor";
import { DatabasePicker } from "./DatabasePicker";
import { KeyPicker } from "./KeyPicker";
import { asName, NEW_TABLE } from "./newTable";
import { TimeColumn } from "./TimeColumn";
import { TopicPicker } from "./TopicPicker";

const KEY_HINT = {
  topic: "Only for topics where a newer message replaces the older one with the same key. Most have none.",
  database: "A job that writes a row with the same key again replaces it. Without a key, it adds one more.",
};

export function TableForm({ table, readOnly }: { table?: StreamTable; readOnly?: boolean }) {
  const navigate = useNavigate();
  const [form, setForm] = useState<TableInput>(table ?? NEW_TABLE);
  const [source, setSource] = useState<"topic" | "database">(table?.connection_id ? "database" : "topic");
  const lake = Boolean(table?.lake); // made by a job or an ingestion: here only its description can be changed
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const set = (change: Partial<TableInput>) => setForm((now) => ({ ...now, ...change }));

  const found = (change: Partial<TableInput>, name: string) =>
    setForm((now) => ({ ...now, ...change, name: table ? now.name : now.name || asName(name) }));

  const change = (to: typeof source) => {
    setSource(to);
    setForm((now) => ({ ...NEW_TABLE, description: now.description }));
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const time = form.columns.find((column) => column.name === form.time_column && /^timestamp/i.test(column.type));
    const names = new Set(form.columns.map((column) => column.name));
    const input = {
      ...form,
      time_column: time?.name ?? null,
      key_columns: form.key_columns.filter((name) => names.has(name)),
    };
    try {
      if (table) await api.changeTable(table.id, input);
      else await api.createTable(input);
      navigate("/tables");
    } catch (failure) {
      setError(failure);
      setSaving(false);
    }
  };

  return (
    <form onSubmit={submit}>
      <fieldset className="panel table-form" disabled={readOnly}>
        {!table && (
          <fieldset className="choices choices--row">
            <legend>Where is the data?</legend>
            {(["topic", "database"] as const).map((value) => (
              <label key={value}>
                <input type="radio" name="source" checked={source === value} onChange={() => change(value)} />
                {value === "topic" ? "In a Kafka topic" : "In a database"}
              </label>
            ))}
          </fieldset>
        )}
        {!lake && source === "topic" && <TopicPicker topic={form.topic} onChange={found} />}
        {!lake && source === "database" && (
          <DatabasePicker connection={form.connection_id} table={form.database_table} onChange={found} />
        )}
        <div className="form-grid">
          <Field label="Table name" hint={table ? "The name stays: saved queries use it" : "Used in SQL: FROM name"}>
            <input
              className="mono"
              value={form.name}
              onChange={(event) => set({ name: event.target.value })}
              pattern="[a-z][a-z0-9_]*"
              title="Start with a small letter; then small letters, digits and _"
              maxLength={63}
              readOnly={Boolean(table)}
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
        {lake && (
          <>
            <p className="muted small">In the lake. Key: {form.key_columns.join(", ") || "none"}. Columns:</p>
            <p>
              {form.columns.map((column) => (
                <code key={column.name} className="column-chip">
                  {column.name} {column.type.toLowerCase()}
                </code>
              ))}
            </p>
          </>
        )}
        {(form.topic || form.database_table) && (
          <>
            <ColumnsEditor columns={form.columns} onChange={(columns) => set({ columns })} />
            <KeyPicker
              columns={form.columns}
              chosen={form.key_columns}
              onChange={(key_columns) => set({ key_columns })}
              hint={KEY_HINT[source]}
            />
            {source === "topic" && <TimeColumn form={form} onChange={set} />}
          </>
        )}
        <ErrorBanner error={error} />
        {!readOnly && (
          <div className="form-actions">
            <button className="btn btn--primary" type="submit" disabled={saving || !form.columns.length}>
              {saving ? "Checking with Flink…" : table ? "Save changes" : "Add table"}
            </button>
            <button className="btn btn--secondary" type="button" onClick={() => navigate("/tables")}>
              Cancel
            </button>
          </div>
        )}
      </fieldset>
    </form>
  );
}
