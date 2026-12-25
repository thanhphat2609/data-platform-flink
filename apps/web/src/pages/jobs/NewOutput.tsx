import { useEffect, useState } from "react";
import { api, type Plan } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ErrorBanner, Loading } from "../../components/states";
import { Field } from "../../components/ui";
import { KeyPicker } from "../tables/KeyPicker";

const NAME = /^[a-z][a-z0-9_]{0,62}$/;

interface Props {
  plan: () => Promise<Plan>; // the columns of the query
  onMade: (table: string) => void;
  onClose: () => void;
}

/** Make a table and its Kafka topic from the columns of a query. */
export function NewOutput({ plan: ask, onMade, onClose }: Props) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [name, setName] = useState("");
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
      await api.createTable({
        name,
        description: "",
        topic: name,
        connection_id: null,
        database_table: null,
        columns: plan!.columns,
        time_column: null,
        late_seconds: 5,
        key_columns: key,
        create_topic: true,
      });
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
            <Field label="Table name" hint="Small letters, digits and _. A Kafka topic with this name is created too">
              <input className="mono" value={name} onChange={(event) => setName(event.target.value)} maxLength={63} />
            </Field>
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
