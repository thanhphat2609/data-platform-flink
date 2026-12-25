import { useMemo } from "react";
import { api, type StreamTable } from "../../api";
import type { Names } from "../../components/CodeEditor";
import { useLoad } from "../../components/ui";

/** What the SQL of a job can name: tables with their columns, and Python functions. */
export function useNames(tables: StreamTable[] | null): Names {
  const functions = useLoad(api.functions);
  return useMemo(
    () => ({
      tables: Object.fromEntries((tables ?? []).map((t) => [t.name, t.columns.map((column) => column.name)])),
      functions: functions.data ?? [],
    }),
    [tables, functions.data],
  );
}
