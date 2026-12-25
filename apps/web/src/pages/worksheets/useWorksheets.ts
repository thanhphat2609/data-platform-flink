// The person's worksheets. They save by themselves a moment after the last key, and at once when the page is left.
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Worksheet } from "../../api";

const SAVE_AFTER_MS = 800;

export function useWorksheets() {
  const [sheets, setSheets] = useState<Worksheet[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [saved, setSaved] = useState(true);
  const waiting = useRef(new Map<string, string>()); // worksheet id → SQL that is not saved yet
  const timer = useRef<ReturnType<typeof setTimeout>>();

  const load = useCallback(() => {
    api.worksheets().then((found) => {
      setSheets(found);
      setError(null);
    }, setError);
  }, []);

  const save = useCallback(async () => {
    clearTimeout(timer.current);
    const changes = [...waiting.current];
    waiting.current.clear();
    try {
      await Promise.all(changes.map(([id, sql]) => api.changeWorksheet(id, { sql })));
      setError(null);
      setSaved(waiting.current.size === 0);
    } catch (failure) {
      // Keep what was not saved, unless something newer waits. The next key, or "Try again", sends it.
      for (const [id, sql] of changes) if (!waiting.current.has(id)) waiting.current.set(id, sql);
      setError(failure);
    }
  }, []);

  useEffect(() => {
    load();
    const leave = (event: BeforeUnloadEvent) => {
      if (waiting.current.size) event.preventDefault();
    };
    window.addEventListener("beforeunload", leave);
    return () => {
      window.removeEventListener("beforeunload", leave);
      if (waiting.current.size) void save();
    };
  }, [load, save]);

  const edit = (id: string, sql: string) => {
    setSheets((all) => all && all.map((sheet) => (sheet.id === id ? { ...sheet, sql } : sheet)));
    waiting.current.set(id, sql);
    setSaved(false);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => void save(), SAVE_AFTER_MS);
  };

  const create = async (sql = "") => {
    const taken = new Set(sheets?.map((sheet) => sheet.name));
    let number = 1;
    while (taken.has(`Worksheet ${number}`)) number += 1;
    const sheet = await api.createWorksheet(`Worksheet ${number}`, sql);
    setSheets((all) => [...(all ?? []), sheet]);
    return sheet;
  };

  const rename = async (id: string, name: string) => {
    const changed = await api.changeWorksheet(id, { name });
    setSheets((all) => all && all.map((sheet) => (sheet.id === id ? { ...sheet, name: changed.name } : sheet)));
  };

  const remove = async (id: string) => {
    waiting.current.delete(id);
    await api.deleteWorksheet(id);
    setSheets((all) => all && all.filter((sheet) => sheet.id !== id));
  };

  const retry = () => (waiting.current.size ? void save() : load());
  return { sheets, error, retry, saved, edit, create, rename, remove };
}
