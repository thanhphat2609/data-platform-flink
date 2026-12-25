import type { ReadFrom } from "../api";

const FROM: { value: ReadFrom; label: string }[] = [
  { value: "earliest", label: "the oldest message" },
  { value: "24h", label: "24 hours ago" },
  { value: "1h", label: "1 hour ago" },
  { value: "15m", label: "15 minutes ago" },
  { value: "latest", label: "now: only new messages" },
];

interface Props {
  label: string;
  value: ReadFrom;
  onChange: (from: ReadFrom) => void;
  past?: boolean; // only what has already happened
}

/** Where in the Kafka topics to start. */
export function ReadFromSelect({ label, value, onChange, past }: Props) {
  return (
    <label className="read-from">
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value as ReadFrom)}>
        {FROM.filter((option) => !past || option.value !== "latest").map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}
