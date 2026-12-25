import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, type StreamTable, type TableInput } from "../../api";
import { ErrorBanner, Loading } from "../../components/states";
import { Field, useLoad } from "../../components/ui";
import { ColumnsEditor } from "./ColumnsEditor";
import { KeyPicker } from "./KeyPicker";

const NEW: TableInput = {
  name: "",
  description: "",
  topic: "",
  columns: [],
  time_column: null,
  late_seconds: 5,
  key_columns: [],
};

/** "Shop.Orders-v1" → "shop_orders_v1" */
const asName = (topic: string) =>
  topic
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^[^a-z]+|_+$/g, "")
    .slice(0, 63);

export function TableForm({ table }: { table?: StreamTable }) {
  const navigate = useNavigate();
  const topics = useLoad(api.topics);
  const [form, setForm] = useState<TableInput>(table ?? NEW);
  const [messages, setMessages] = useState<string[] | null>(null);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const set = (change: Partial<TableInput>) => setForm((now) => ({ ...now, ...change }));
  const times = form.columns.filter((column) => /^timestamp/i.test(column.type));

  /** Fill in what the messages tell. The person can still change everything. */
  const readTopic = async (topic: string) => {
    set({ topic });
    setMessages(null);
    if (!topic) return;
    setReading(true);
    setError(null);
    try {
      const preview = await api.previewTopic(topic);
      const time = preview.columns.find((column) => column.type.startsWith("TIMESTAMP"));
      setMessages(preview.messages);
      set({ columns: preview.columns, time_column: time?.name ?? null });
      if (!table) setForm((now) => ({ ...now, name: now.name || asName(topic) }));
    } catch (failure) {
      setError(failure);
    } finally {
      setReading(false);
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    const time_column = times.some((column) => column.name === form.time_column) ? form.time_column : null;
    const names = new Set(form.columns.map((column) => column.name));
    const key_columns = form.key_columns.filter((name) => names.has(name));
    const input = { ...form, time_column, key_columns };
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
    <form className="panel table-form" onSubmit={submit}>
      <ErrorBanner error={topics.error} onRetry={() => void topics.reload()} />
      <div className="form-grid">
        <Field label="Kafka topic" hint="The columns are filled in from its newest messages">
          <select value={form.topic} onChange={(event) => void readTopic(event.target.value)} required>
            <option value="">Choose a topic</option>
            {form.topic && !topics.data?.some((topic) => topic.name === form.topic) && <option>{form.topic}</option>}
            {topics.data?.map((topic) => (
              <option key={topic.name} value={topic.name}>
                {topic.name}
                {topic.tables.length > 0 && ` (used by ${topic.tables.join(", ")})`}
              </option>
            ))}
          </select>
        </Field>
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
      {reading && <Loading what="the newest messages" />}
      {messages?.length === 0 && <p className="muted">This topic has no messages yet. Add the columns yourself.</p>}
      {messages !== null && messages.length > 0 && (
        <details>
          <summary>Newest messages</summary>
          <pre className="messages">{messages.join("\n")}</pre>
        </details>
      )}
      {form.topic && !reading && (
        <>
          <ColumnsEditor columns={form.columns} onChange={(columns) => set({ columns })} />
          <KeyPicker
            columns={form.columns}
            chosen={form.key_columns}
            onChange={(key_columns) => set({ key_columns })}
            hint="Only for topics where a newer message replaces the older one with the same key. Most have none."
          />
          <div className="form-grid">
            <Field label="Time column" hint="When it happened. Needed to count per minute or hour">
              <select
                value={form.time_column ?? ""}
                onChange={(event) => set({ time_column: event.target.value || null })}
              >
                <option value="">None</option>
                {times.map((column) => (
                  <option key={column.name}>{column.name}</option>
                ))}
              </select>
            </Field>
            {form.time_column && (
              <Field label="Wait for late messages (seconds)" hint="Longer: more complete, but later results">
                <input
                  type="number"
                  min={0}
                  max={86400}
                  value={form.late_seconds}
                  onChange={(event) => set({ late_seconds: Number(event.target.value) })}
                  required
                />
              </Field>
            )}
          </div>
        </>
      )}
      <ErrorBanner error={error} />
      <div className="form-actions">
        <button className="btn btn--primary" type="submit" disabled={saving || reading || !form.columns.length}>
          {saving ? "Checking with Flink…" : table ? "Save changes" : "Add table"}
        </button>
        <button className="btn btn--secondary" type="button" onClick={() => navigate("/tables")}>
          Cancel
        </button>
      </div>
    </form>
  );
}
