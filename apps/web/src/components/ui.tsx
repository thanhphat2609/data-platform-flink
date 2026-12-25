import { cloneElement, useCallback, useEffect, useId, useState, type ReactElement, type ReactNode } from "react";

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="toolbar">
      <h1>{title}</h1>
      <div className="toolbar__actions">{children}</div>
    </header>
  );
}

/** Load data when the page opens, and again every `everyMs` while the browser tab is visible. */
export function useLoad<T>(load: () => Promise<T>, everyMs = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  // `load` is a constant such as api.tables, so the first one is the right one.
  const [first] = useState(() => load);
  const reload = useCallback(async () => {
    try {
      setData(await first());
      setError(null);
    } catch (failure) {
      setError(failure);
    }
  }, [first]);
  useEffect(() => {
    void reload();
    if (!everyMs) return;
    const timer = setInterval(() => document.hidden || void reload(), everyMs);
    return () => clearInterval(timer);
  }, [reload, everyMs]);
  return { data, error, reload };
}

/** A labelled control. The label and the hint are tied to it by id, for screen readers. */
export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactElement }) {
  const id = useId();
  const control = children as ReactElement<Record<string, unknown>>;
  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      {cloneElement(control, { id, "aria-describedby": hint ? `${id}-hint` : undefined })}
      {hint && (
        <span className="field__hint" id={`${id}-hint`}>
          {hint}
        </span>
      )}
    </div>
  );
}
