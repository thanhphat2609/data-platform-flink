import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, type PythonFunction } from "../../api";
import { CodeEditor } from "../../components/CodeEditor";
import { ErrorBanner } from "../../components/states";
import { Field } from "../../components/ui";
import { TryPanel } from "./TryPanel";

const EXAMPLE = `from pyflink.table.udf import udf


@udf(result_type="STRING")
def size_of(amount):
    if amount is None:
        return None
    return "large" if amount > 100 else "small"
`;

/** The function under the last decorator, which is the one that SQL calls. */
const nameIn = (code: string) => [...code.matchAll(/^@ud\w+\([^]*?\n(?:def|class)\s+(\w+)/gm)].at(-1)?.[1] ?? "";

export function FunctionForm({ made, readOnly }: { made?: PythonFunction; readOnly: boolean }) {
  const navigate = useNavigate();
  const [code, setCode] = useState(made?.newest_version.code ?? EXAMPLE);
  const [description, setDescription] = useState(made?.description ?? "");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const name = made?.name ?? nameIn(code);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      if (made) await api.changeFunction(name, { description, code });
      else await api.createFunction({ name, description, code });
      navigate("/functions");
    } catch (failure) {
      setError(failure);
      setSaving(false);
    }
  };

  return (
    <>
      <form onSubmit={submit}>
        <fieldset className="panel function-form" disabled={readOnly}>
          <Field label="Description" hint="Optional. What goes in, and what comes out">
            <input value={description} onChange={(event) => setDescription(event.target.value)} maxLength={500} />
          </Field>
          <div className="job-form__code">
            <CodeEditor label="Python of the function" initial={code} onChange={setCode} />
          </div>
          <p className="muted small">
            {name ? (
              <>
                In SQL: <code>SELECT {name}(…) FROM …</code>. <code>result_type</code> is a type of Flink SQL, such as
                STRING, INT, DOUBLE or DECIMAL(10, 2). numpy and pandas are there.
              </>
            ) : (
              <>
                Write <code>@udf(result_type="STRING")</code> above a <code>def</code>. Its name is the name in SQL.
              </>
            )}
          </p>
          <ErrorBanner error={error} />
          {!readOnly && (
            <div className="form-actions">
              <button className="btn btn--primary" type="submit" disabled={saving || !name}>
                {saving ? "Checking with Flink…" : made ? "Save changes" : "Save function"}
              </button>
              <button className="btn btn--secondary" type="button" onClick={() => navigate("/functions")}>
                Cancel
              </button>
            </div>
          )}
        </fieldset>
      </form>
      {!readOnly && <TryPanel name={name} code={code} />}
    </>
  );
}
