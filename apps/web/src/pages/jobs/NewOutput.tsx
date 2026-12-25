import { useEffect, useState } from "react";
import { api, type Plan } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ErrorBanner, Loading } from "../../components/states";
import { Field } from "../../components/ui";
import { KeyPicker } from "../tables/KeyPicker";
import { NEW_TABLE } from "../tables/newTable";

const NAME = /^[a-z][a-z0-9_]{0,62}$/;
const WHERE = [
  { value: "lake", label: "In the lake", hint: "Keeps all rows. For reports, other jobs and other tools" },
  { value: "topic", label: "In Kafka", hint: "A new topic. For programs that need each row at once" },
] as const;

interface Props {
  plan: () => Promise<Plan>; // the columns of the query
  onMade: (table: string) => void;
  onClose: () => void;
}

/** Make a table from the columns of a query: in the lake, or as a Kafka topic. */
export function NewOutput({ plan: ask, onMade, onClose }: Props) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [name, setName] = useState("");
  const [where, setWhere] = useState<"lake" | "topic">("lake");
  const [key, setKey] = useState<string[]>([]);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    ask().then(setPlan, setError);
    // Once: the query does not change while the dialog is open.
  }, []);

  const make = async () => {
    setBusy(true);
    setError(null);
    try {
      const place = where === "topic" ? { topic: name, create_topic: true } : { lake: true };
      await api.createTable({ ...NEW_TABLE, name, columns: plan!.columns, key_columns: key, ...place });
      onMade(name);
    } catch (failure) {
      setError(failure);
      setBusy(false);
    }
  };

  const ready = plan && NAME.test(name) && (!plan.updates || key.length > 0);
  return (
    <Dialog label="New table for the results" onClose={onClose}>
      <div className="dialog__body">
        <h2>New table for the results</h2>
        {!plan && !error && <Loading what="the columns of the query" />}
        {plan && (
          <>
            <Field label="Table name" hint="Small letters, digits and _">
              <input className="mono" value={name} onChange={(event) => setName(event.target.value)} maxLength={63} />
            </Field>
            <fieldset className="choices">
              <legend>Where</legend>
              {WHERE.map(({ value, label, hint }) => (
                <label key={value}>
                  <input type="radio" name="where" checked={where === value} onChange={() => setWhere(value)} />
                  <span>
                    {label}
                    <span className="muted small">{hint}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            <p className="small">
              Columns:{" "}
              {plan.columns.map((column) => (
                <code key={column.name} className="column-chip">
                  {column.name} {column.type.toLowerCase()}
                </code>
              ))}
            </p>
            {plan.updates && (
              <KeyPicker
                columns={plan.columns}
                chosen={key}
                onChange={setKey}
                hint="Rows of this query change later. What says which row it is? Usually the columns after GROUP BY."
              />
            )}
          </>
        )}
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--primary" type="button" disabled={!ready || busy} onClick={() => void make()}>
            {busy ? "Creating…" : "Create table"}
          </button>
        </div>
      </div>
    </Dialog>
  );
}
