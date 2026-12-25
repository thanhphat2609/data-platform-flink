// One live query: start it, ask for its rows every second while it runs, stop it.
import { useEffect, useRef, useState } from "react";
import { api, type Query, type ReadFrom } from "../../api";

const ASK_EVERY_MS = 1000;

export function useQuery() {
  const [query, setQuery] = useState<Query | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const active = query !== null && query.ended_at === null;

  const now = useRef(query);
  now.current = query;

  useEffect(() => {
    if (!active) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const ask = async () => {
      const { id, version } = now.current!;
      try {
        const newer = await api.query(id, version);
        if (stopped) return;
        if (newer) setQuery(newer);
        setError(null);
      } catch (failure) {
        if (stopped) return;
        setError(failure);
      }
      timer = setTimeout(ask, ASK_EVERY_MS);
    };
    timer = setTimeout(ask, 300);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [active, query?.id]);

  const act = async (action: () => Promise<Query>) => {
    setBusy(true);
    setError(null);
    try {
      setQuery(await action());
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  };

  const run = (sql: string, from: ReadFrom) =>
    act(async () => {
      if (active) await api.stopQuery(query.id); // running again replaces the query, it does not add one
      return api.run(sql, from);
    });
  const stop = () => act(() => api.stopQuery(query!.id));

  return { query, active, busy, error, run, stop };
}
