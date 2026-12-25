// Who is signed in. Shows the sign-in page until somebody is.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, SIGNED_OUT, type Owned, type Person } from "./api";
import { ErrorBanner } from "./components/states";
import { SignInPage } from "./pages/SignInPage";

interface Auth {
  me: Person;
  signOut: () => void;
}
const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth outside AuthProvider");
  return auth;
}

/** What the person who is signed in may do. The API checks it too: this only hides what would be refused. */
export function useMay() {
  const { role, team } = useAuth().me;
  const admin = role === "admin";
  return {
    admin,
    build: role !== "viewer",
    change: (thing: Owned) => admin || (role === "editor" && thing.team === team),
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Person | null>();
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => {
    setError(null);
    api.me().then(setMe, (failure) => {
      if (failure instanceof ApiError && failure.status === 401) setMe(null);
      else setError(failure);
    });
  }, []);
  useEffect(() => {
    load();
    const signedOut = () => setMe(null);
    window.addEventListener(SIGNED_OUT, signedOut);
    return () => window.removeEventListener(SIGNED_OUT, signedOut);
  }, [load]);

  if (error) return <ErrorBanner error={error} onRetry={load} />;
  if (me === undefined) return null;
  if (me === null) return <SignInPage onSignedIn={setMe} />;
  const signOut = () => void api.signOut().finally(() => setMe(null));
  return <AuthContext.Provider value={{ me, signOut }}>{children}</AuthContext.Provider>;
}
