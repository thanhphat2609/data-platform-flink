import type { TableInput } from "../../api";
import { Field } from "../../components/ui";

interface Props {
  form: TableInput;
  onChange: (change: Partial<TableInput>) => void;
}

/** The column that says when something happened, and how long to wait for messages that come late. */
export function TimeColumn({ form, onChange }: Props) {
  const times = form.columns.filter((column) => /^timestamp/i.test(column.type));
  return (
    <div className="form-grid">
      <Field label="Time column" hint="When it happened. Needed to count per minute or hour">
        <select
          value={form.time_column ?? ""}
          onChange={(event) => onChange({ time_column: event.target.value || null })}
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
            onChange={(event) => onChange({ late_seconds: Number(event.target.value) })}
            required
          />
        </Field>
      )}
    </div>
  );
}
