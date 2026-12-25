import { Plus, X } from "lucide-react";
import type { Column } from "../../api";

const TYPES = [
  "STRING",
  "BIGINT",
  "INT",
  "DOUBLE",
  "DECIMAL(18, 2)",
  "BOOLEAN",
  "DATE",
  "TIMESTAMP_LTZ(3)",
  "TIMESTAMP(3)",
];

/** One line for each column. The type can be chosen, or typed for lists and nested fields. */
export function ColumnsEditor({ columns, onChange }: { columns: Column[]; onChange: (columns: Column[]) => void }) {
  const set = (index: number, change: Partial<Column>) =>
    onChange(columns.map((column, place) => (place === index ? { ...column, ...change } : column)));
  return (
    <fieldset className="columns">
      <legend>Columns</legend>
      <datalist id="column-types">
        {TYPES.map((type) => (
          <option key={type} value={type} />
        ))}
      </datalist>
      {columns.map((column, index) => (
        <div className="columns__row" key={index}>
          <input
            className="mono"
            aria-label={`Name of column ${index + 1}`}
            placeholder="name"
            value={column.name}
            onChange={(event) => set(index, { name: event.target.value })}
            required
          />
          <input
            className="mono"
            aria-label={`Type of column ${index + 1}`}
            placeholder="type"
            list="column-types"
            value={column.type}
            onChange={(event) => set(index, { type: event.target.value })}
            required
          />
          <button
            className="btn btn--icon"
            type="button"
            aria-label={`Remove column ${column.name || index + 1}`}
            title="Remove"
            onClick={() => onChange(columns.filter((_, place) => place !== index))}
          >
            <X size={14} aria-hidden="true" />
          </button>
        </div>
      ))}
      <button
        className="btn btn--secondary"
        type="button"
        onClick={() => onChange([...columns, { name: "", type: "STRING" }])}
      >
        <Plus size={14} aria-hidden="true" />
        Add a column
      </button>
    </fieldset>
  );
}
