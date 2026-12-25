import { useState } from "react";
import { api, type TableInput } from "../../api";
import { ErrorBanner, Loading } from "../../components/states";
import { Field, useLoad } from "../../components/ui";

interface Props {
  topic: string | null;
  onChange: (found: Partial<TableInput>, name: string) => void;
}

/** Choose a Kafka topic, and take the columns from its newest messages. */
export function TopicPicker({ topic, onChange }: Props) {
  const topics = useLoad(api.topics);
  const [messages, setMessages] = useState<string[] | null>(null);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const read = async (chosen: string) => {
    onChange({ topic: chosen || null, columns: [] }, chosen);
    setMessages(null);
    if (!chosen) return;
    setReading(true);
    setError(null);
    try {
      const preview = await api.previewTopic(chosen);
      const time = preview.columns.find((column) => column.type.startsWith("TIMESTAMP"));
      setMessages(preview.messages);
      onChange({ topic: chosen, columns: preview.columns, time_column: time?.name ?? null }, chosen);
    } catch (failure) {
      setError(failure);
    } finally {
      setReading(false);
    }
  };

  return (
    <>
      <Field label="Kafka topic" hint="The columns are filled in from its newest messages">
        <select value={topic ?? ""} onChange={(event) => void read(event.target.value)} required>
          <option value="">Choose a topic</option>
          {topic && !topics.data?.some(({ name }) => name === topic) && <option>{topic}</option>}
          {topics.data?.map(({ name, tables }) => (
            <option key={name} value={name}>
              {name}
              {tables.length > 0 && ` (used by ${tables.join(", ")})`}
            </option>
          ))}
        </select>
      </Field>
      <ErrorBanner error={topics.error} onRetry={() => void topics.reload()} />
      <ErrorBanner error={error} />
      {reading && <Loading what="the newest messages" />}
      {messages?.length === 0 && <p className="muted">This topic has no messages yet. Add the columns yourself.</p>}
      {messages !== null && messages.length > 0 && (
        <details>
          <summary>Newest messages</summary>
          <pre className="messages">{messages.join("\n")}</pre>
        </details>
      )}
    </>
  );
}
