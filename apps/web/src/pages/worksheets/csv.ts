import type { Query } from "../../api";
import { cell } from "../../format";

/** Quoted when needed. A text that a spreadsheet would run as a formula gets a ' in front. */
function field(value: unknown): string {
  if (value === null) return "";
  const text = typeof value === "string" && /^[=+\-@\t\r]/.test(value) ? `'${value}` : cell(value);
  return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function downloadCsv(query: Query) {
  const lines = [query.columns.map((column) => column.name), ...query.rows].map((row) => row.map(field).join(","));
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `query-${query.id}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}
