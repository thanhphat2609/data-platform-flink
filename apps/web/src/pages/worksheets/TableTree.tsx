import { ChevronRight, Play, Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import type { StreamTable } from "../../api";
import { useMay } from "../../auth";

interface Props {
  tables: StreamTable[];
  onInsert: (text: string) => void;
  onQuery: (table: string) => void;
}

/** The tables and their columns. A click on a name puts it into the query. */
export function TableTree({ tables, onInsert, onQuery }: Props) {
  const { build } = useMay();
  const [open, setOpen] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const shown = tables.filter((table) => table.name.includes(filter.trim().toLowerCase()));
  return (
    <aside className="tree" aria-label="Tables">
      <div className="tree__head">
        <h2>Tables</h2>
        {build && (
          <Link className="btn btn--icon" to="/tables/new" aria-label="Add a table" title="Add a table">
            <Plus size={16} aria-hidden="true" />
          </Link>
        )}
      </div>
      <input
        type="search"
        placeholder="Find a table"
        aria-label="Find a table"
        value={filter}
        onChange={(event) => setFilter(event.target.value)}
      />
      {tables.length === 0 && <p className="muted small">No tables yet. Add one from a Kafka topic or a database.</p>}
      {tables.length > 0 && shown.length === 0 && <p className="muted small">No table has this name.</p>}
      <ul>
        {shown.map((table) => (
          <li key={table.id}>
            <div className="tree__row">
              <button
                type="button"
                className="tree__name"
                aria-expanded={open === table.name}
                title={table.description || table.topic || table.database_table || "In the lake"}
                onClick={() => setOpen(open === table.name ? null : table.name)}
              >
                <ChevronRight size={14} aria-hidden="true" />
                <span>{table.name}</span>
              </button>
              <button
                type="button"
                className="btn btn--icon"
                aria-label={`Query ${table.name}`}
                title={`Query ${table.name}`}
                onClick={() => onQuery(table.name)}
              >
                <Play size={14} aria-hidden="true" />
              </button>
            </div>
            {open === table.name && (
              <ul className="tree__columns">
                {table.columns.map((column) => (
                  <li key={column.name}>
                    <button type="button" title="Put into the query" onClick={() => onInsert(column.name)}>
                      <span>{column.name}</span>
                      <span className="muted">{column.type.toLowerCase()}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </aside>
  );
}
