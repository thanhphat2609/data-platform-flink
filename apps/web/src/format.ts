// Dates and values in words that people read.
const relative = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

export function ago(iso: string): string {
  const seconds = (Date.parse(iso) - Date.now()) / 1000;
  const [unit, size] = (
    [
      ["day", 86400],
      ["hour", 3600],
      ["minute", 60],
    ] as const
  ).find(([, length]) => Math.abs(seconds) >= length) ?? ["second", 1];
  return relative.format(Math.round(seconds / size), unit);
}

export const exact = (iso: string): string => new Date(iso).toLocaleString();

/** Time between two dates, such as "4 s" or "2 min 5 s". */
export function duration(from: string, to: string | null): string {
  const seconds = Math.max(0, Math.round(((to ? Date.parse(to) : Date.now()) - Date.parse(from)) / 1000));
  return seconds < 60 ? `${seconds} s` : `${Math.floor(seconds / 60)} min ${seconds % 60} s`;
}

export function bytes(count: number): string {
  const [unit, size] = (
    [
      ["GB", 1e9],
      ["MB", 1e6],
      ["kB", 1e3],
    ] as const
  ).find(([, length]) => count >= length) ?? ["B", 1];
  return `${(count / size).toLocaleString("en", { maximumFractionDigits: 1 })} ${unit}`;
}

/** One cell of a result. Objects and lists become JSON. */
export function cell(value: unknown): string {
  return typeof value === "object" && value !== null ? JSON.stringify(value) : String(value);
}

export function plural(count: number, word: string): string {
  return `${count.toLocaleString("en")} ${word}${count === 1 ? "" : "s"}`;
}
