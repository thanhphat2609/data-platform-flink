import { useState, type FormEvent } from "react";
import { api, type Person, type PersonInput, type Role } from "../../api";
import { useAuth } from "../../auth";
import { Dialog } from "../../components/Dialog";
import { ErrorBanner } from "../../components/states";
import { TeamInput } from "../../components/TeamInput";
import { Field } from "../../components/ui";
import { ROLES } from "./roles";

interface Props {
  person?: Person;
  onSaved: () => void;
  onClose: () => void;
}

export function PersonDialog({ person, onSaved, onClose }: Props) {
  const { me } = useAuth();
  const [form, setForm] = useState<PersonInput>(person ?? { name: "", role: "editor", team: "" });
  const [email, setEmail] = useState(person?.email ?? "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const set = (change: Partial<PersonInput>) => setForm((now) => ({ ...now, ...change }));

  const save = async () => {
    const { name, role, team } = form;
    if (!person) return api.addPerson({ name, role, team, email, password });
    if (password) await api.resetPassword(person.id, password); // first: it may be refused
    return api.changePerson(person.id, { name, role, team });
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save().then(onSaved, setError);
  };
  const title = person ? `Change ${person.name}` : "Add a person";
  return (
    <Dialog label={title} onClose={onClose}>
      <form className="dialog__body" onSubmit={submit}>
        <h2>{title}</h2>
        <div className="form-grid">
          <Field label="Name">
            <input
              value={form.name}
              onChange={(event) => set({ name: event.target.value })}
              maxLength={100}
              autoComplete="off"
              required
            />
          </Field>
          <Field label="Email" hint="Used to sign in. No mail is sent">
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              readOnly={Boolean(person)}
              autoComplete="off"
              required
            />
          </Field>
          <TeamInput value={form.team} onChange={(team) => set({ team })} hint="Owns the tables and jobs" required />
          {person?.id !== me.id && (
            <Field label={person ? "New password" : "Password"} hint={person ? PASSWORD.change : PASSWORD.first}>
              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="new-password"
                required={!person}
              />
            </Field>
          )}
        </div>
        {person?.id !== me.id && (
          <fieldset className="choices">
            <legend>Role</legend>
            {(Object.keys(ROLES) as Role[]).map((role) => (
              <label key={role}>
                <input type="radio" name="role" checked={form.role === role} onChange={() => set({ role })} />
                <span>
                  {ROLES[role].label}
                  <span className="muted small">{ROLES[role].may}</span>
                </span>
              </label>
            ))}
          </fieldset>
        )}
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--primary" type="submit">
            {person ? "Save" : "Add"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

const PASSWORD = {
  first: "At least 12 characters. Tell it to the person, who changes it after signing in",
  change: "Empty: the old one stays. A new one signs the person out everywhere",
};
