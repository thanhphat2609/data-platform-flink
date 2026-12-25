import { Play } from "lucide-react";
import { useState } from "react";
import { api, type Tried } from "../../api";
import { ErrorBanner } from "../../components/states";
import { Field } from "../../components/ui";

/** `"Hanoi", 3` → ["Hanoi", 3] */
function argumentsIn(line: string): unknown[] {
  try {
    return JSON.parse(`[${line}]`);
  } catch {
    throw new Error(`Cannot read ${line}. Write texts in double quotes, for example "Hanoi", 3, null`);
  }
}

const linesOf = (text: string) => text.split("\n").filter((line) => line.trim());

/** Call the function with some values, before it is saved. */
export function TryPanel({ name, code }: { name: string; code: string }) {
  const [values, setValues] = useState("");
  const [tried, setTried] = useState<(Tried & { lines: string[] }) | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    setBusy(true);
    setError(null);
    setTried(null);
    const lines = linesOf(values);
    try {
      setTried({ ...(await api.tryFunction(name, code, lines.map(argumentsIn))), lines });
    } catch (failure) {
      setError(failure);
    }
    setBusy(false);
  };

  return (
    <section className="panel function-form" aria-label="Try it">
      <h2>Try it</h2>
      <Field label="Values" hint='One call on each line, for example "Hanoi", 3'>
        <textarea className="mono" rows={3} value={values} onChange={(event) => setValues(event.target.value)} />
      </Field>
      <div>
        <button
          className="btn btn--secondary"
          type="button"
          disabled={busy || !name || !values.trim()}
          onClick={() => void run()}
        >
          <Play size={14} aria-hidden="true" />
          {busy ? "Running…" : "Run"}
        </button>
      </div>
      <ErrorBanner error={error ?? (tried?.problem ? new Error(tried.problem.message) : null)} />
      {tried && !tried.problem && (
        <div className="table-scroll" role="status">
          <table className="table">
            <thead>
              <tr>
                <th>Call</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {tried.lines.map((line, index) => (
                <tr key={index}>
                  <td>
                    <code>
                      {name}({line})
                    </code>
                  </td>
                  <td>
                    <code>{JSON.stringify(tried.rows[index])}</code>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {tried?.printed && <pre className="messages">{tried.printed}</pre>}
    </section>
  );
}
