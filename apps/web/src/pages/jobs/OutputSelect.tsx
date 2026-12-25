import { useState } from "react";
import type { Plan, StreamTable } from "../../api";
import { useMay } from "../../auth";
import { Field } from "../../components/ui";
import { NewOutput } from "./NewOutput";

interface Props {
  value: string;
  onChange: (output: string) => void;
  tables: { data: StreamTable[] | null; reload: () => Promise<void> };
  plan: () => Promise<Plan>;
}

/** Where a query writes: a saved table, or a new one made from its columns. */
export function OutputSelect({ value, onChange, tables, plan }: Props) {
  const may = useMay();
  const [making, setMaking] = useState(false);
  return (
    <>
      <Field label="Write the results to" hint="A table of your team. Names and types of the columns must fit">
        <select
          value={value}
          onChange={(event) => (event.target.value === "+" ? setMaking(true) : onChange(event.target.value))}
          required
        >
          <option value="">Choose a table</option>
          <option value="+">New Kafka table for these results…</option>
          {tables.data?.filter(may.change).map((table) => (
            <option key={table.name} value={table.name}>
              {table.name}
              {table.key_columns.length > 0 && ` (key: ${table.key_columns.join(", ")})`}
            </option>
          ))}
        </select>
      </Field>
      {making && (
        <NewOutput
          plan={plan}
          onClose={() => setMaking(false)}
          onMade={(output) => {
            void tables.reload().then(() => onChange(output));
            setMaking(false);
          }}
        />
      )}
    </>
  );
}
