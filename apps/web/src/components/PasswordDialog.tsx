import { useState, type FormEvent } from "react";
import { api } from "../api";
import { Dialog } from "./Dialog";
import { ErrorBanner } from "./states";
import { Field } from "./ui";

/** Everybody can change their own password. */
export function PasswordDialog({ onClose }: { onClose: () => void }) {
  const [old, setOld] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    api.changePassword(old, password).then(onClose, setError);
  };
  return (
    <Dialog label="Change your password" onClose={onClose}>
      <form className="dialog__body" onSubmit={submit}>
        <h2>Change your password</h2>
        <Field label="Password now">
          <input
            type="password"
            autoComplete="current-password"
            value={old}
            onChange={(event) => setOld(event.target.value)}
            required
          />
        </Field>
        <Field label="New password" hint="At least 12 characters. You are signed out in every other browser">
          <input
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
          />
        </Field>
        <ErrorBanner error={error} />
        <div className="dialog__actions">
          <button className="btn btn--secondary" type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="btn btn--primary" type="submit">
            Change password
          </button>
        </div>
      </form>
    </Dialog>
  );
}
