import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type TableInput } from "../../api";
import { ErrorBanner, Loading } from "../../components/states";
import { Field, useLoad } from "../../components/ui";

interface Props {
  connection: string | null;
  table: string | null;
  onChange: (found: Partial<TableInput>, name: string) => void;
}

/** Choose a table of a database. The database itself says which columns and which key it has. */
export function DatabasePicker({ connection, table, onChange }: Props) {
  const connections = useLoad(api.connections);
  const [tables, setTables] = useState<string[] | null>(null);
  const [skipped, setSkipped] = useState<string[]>([]);
  const [reading, setReading] = useState("");
  const [error, setError] = useState<unknown>(null);

  const read = async (what: string, action: () => Promise<void>) => {
    setReading(what);
    setError(null);
    await action().catch(setError);
    setReading("");
  };

  useEffect(() => {
    setTables(null);
    if (connection) void read("the tables", async () => setTables(await api.databaseTables(connection)));
  }, [connection]);

  const choose = (name: string) => {
    onChange({ database_table: name || null, columns: [] }, name);
    setSkipped([]);
    if (!name || !connection) return;
    void read("the columns", async () => {
      const found = await api.databaseTable(connection, name);
      setSkipped(found.skipped);
      onChange({ database_table: name, columns: found.columns, key_columns: found.key_columns }, name);
    });
  };

  return (
    <>
      <div className="form-grid">
        <Field label="Connection">
          <select
            value={connection ?? ""}
            onChange={(event) =>
              onChange({ connection_id: event.target.value || null, database_table: null, columns: [] }, "")
            }
            required
          >
            <option value="">Choose a connection</option>
            {connections.data?.map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </Field>
        {connection && (tables || table) && (
          <Field label="Table in the database" hint="Columns and key are filled in from the database">
            <select value={table ?? ""} onChange={(event) => choose(event.target.value)} required>
              <option value="">Choose a table</option>
              {table && !tables?.includes(table) && <option>{table}</option>}
              {tables?.map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          </Field>
        )}
      </div>
      {connections.data?.length === 0 && (
        <p className="muted">
          There is no connection yet. <Link to="/connections">Add one</Link> first.
        </p>
      )}
      <ErrorBanner error={error ?? connections.error} />
      {reading && <Loading what={reading} />}
      {skipped.length > 0 && (
        <p className="muted">
          Left out, because Flink cannot read their type: <code>{skipped.join(", ")}</code>
        </p>
      )}
    </>
  );
}
