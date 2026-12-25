import { LogIn } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, type Person } from "../api";
import { Brand } from "../components/Brand";
import { ErrorBanner } from "../components/states";
import { Field } from "../components/ui";

export function SignInPage({ onSignedIn }: { onSignedIn: (me: Person) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      onSignedIn(await api.signIn(email, password));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : String(failure));
      setBusy(false);
    }
  }

  return (
    <main className="signin">
      <div className="signin__card">
        <Brand />
        <form className="signin__form" onSubmit={submit} aria-labelledby="signin-title">
          <h1 id="signin-title">Sign in</h1>
          <Field label="Email">
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="username"
              required
            />
          </Field>
          <Field label="Password">
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </Field>
          <ErrorBanner error={error} />
          <button className="btn btn--primary" type="submit" disabled={busy}>
            <LogIn size={14} aria-hidden="true" />
            Sign in
          </button>
          <p className="muted small">No account? Ask your data team.</p>
        </form>
      </div>
    </main>
  );
}
