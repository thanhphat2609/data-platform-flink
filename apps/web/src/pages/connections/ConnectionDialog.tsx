import { useState, type FormEvent } from "react";
import { api, type Connection, type ConnectionInput } from "../../api";
import { Dialog } from "../../components/Dialog";
import { ErrorBanner } from "../../components/states";
import { Field } from "../../components/ui";
import { KINDS } from "./kinds";

interface Props {
  connection?: Connection;
  onSaved: () => void;
  onClose: () => void;
}

const NEW: ConnectionInput = {
  name: "",
  kind: "mysql",
  host: "",
  port: KINDS.mysql.port,
  database: "",
  username: "",
  tls: "verify",
  follow: false,
};

export function ConnectionDialog({ connection, onSaved, onClose }: Props) {
  const [form, setForm] = useState<ConnectionInput>(connection ?? NEW);
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const set = (change: Partial<ConnectionInput>) => setForm((now) => ({ ...now, ...change }));

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      if (connection) await api.changeConnection(connection.id, { ...form, password: password || undefined });
      else await api.createConnection({ ...form, password });
      onSaved();
    } catch (failure) {
      setError(failure);
      setSaving(false);
    }
  };

  const text = (field: "name" | "host" | "database" | "username") => ({
    value: form[field],
    onChange: (event: { target: { value: string } }) => set({ [field]: event.target.value }),
    required: true,
    autoComplete: "off",
  });
  const title = connection ? `Change ${connection.name}` : "Add a connection";
  return (
    <Dialog label={title} onClose={onClose}>
      <form className="dialog__body" onSubmit={submit}>
        <h2>{title}</h2>
        <div className="form-grid">
          <Field label="Name">
            <input {...text("name")} maxLength={100} />
          </Field>
          <Field label="Kind">
            <select
              value={form.kind}
              onChange={(event) => {
                const kind = event.target.value as ConnectionInput["kind"];
                set({ kind, port: KINDS[kind].port });
              }}
            >
              {Object.entries(KINDS).map(([kind, { label }]) => (
                <option key={kind} value={kind}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Server" hint="A read replica is best, when there is one">
            <input {...text("host")} />
          </Field>
          <Field label="Port">
            <input
              type="number"
              min={1}
              max={65535}
              value={form.port}
              onChange={(event) => set({ port: Number(event.target.value) })}
              required
            />
          </Field>
          <Field label="Database">
            <input {...text("database")} />
          </Field>
          <Field label="User" hint="Give it only the rights that jobs need">
            <input {...text("username")} />
          </Field>
          <Field
            label="Password"
            hint={connection ? "Empty: the old one stays" : "Stored locked, and never shown again"}
          >
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="new-password"
              required={!connection}
            />
          </Field>
          <Field label="Certificate" hint="The connection is always encrypted">
            <select value={form.tls} onChange={(event) => set({ tls: event.target.value as ConnectionInput["tls"] })}>
              <option value="verify">Check it (safest)</option>
              <option value="trust">Trust any (for a server in your own network)</option>
            </select>
          </Field>
          <Field label="In streaming jobs" hint={form.follow ? KINDS[form.kind].needs : "Needs only the right to read"}>
            <select value={String(form.follow)} onChange={(event) => set({ follow: event.target.value === "true" })}>
              <option value="false">Read each table once</option>
              <option value="true">Follow every change of its rows</option>
            </select>
          </Field>
        </div>
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--primary" type="submit" disabled={saving}>
            {saving ? "Trying it…" : "Try and save"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
