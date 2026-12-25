// From a schedule that people choose to cron, and from cron to words.
export type Every = "hour" | "day" | "week" | "cron";
export interface Schedule {
  every: Every;
  time: string; // "06:30"; of an hourly schedule only the minutes count
  weekday: number; // 0 is Sunday
  cron: string;
}

export const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const SIMPLE = /^(\d{1,2}) (\d{1,2}|\*) \* \* ([0-6]|\*)$/;
const two = (value: string) => value.padStart(2, "0");

export function read(cron: string): Schedule {
  const found = SIMPLE.exec(cron);
  const start = { time: "06:00", weekday: 1, cron };
  if (!found || (found[2] === "*" && found[3] !== "*")) return { ...start, every: "cron" };
  const [, minute, hour, weekday] = found;
  if (hour === "*") return { ...start, every: "hour", time: `00:${two(minute)}` };
  const time = `${two(hour)}:${two(minute)}`;
  return weekday === "*" ? { ...start, every: "day", time } : { ...start, every: "week", time, weekday: +weekday };
}

export function write({ every, time, weekday, cron }: Schedule): string {
  const [hour, minute] = time.split(":").map(Number);
  if (every === "hour") return `${minute} * * * *`;
  if (every === "day") return `${minute} ${hour} * * *`;
  return every === "week" ? `${minute} ${hour} * * ${weekday}` : cron;
}

export function inWords(cron: string): string {
  const { every, time, weekday } = read(cron);
  if (every === "hour") return `Every hour, at minute ${Number(time.slice(3))}`;
  if (every === "day") return `Every day at ${time}`;
  return every === "week" ? `Every ${WEEKDAYS[weekday]} at ${time}` : cron;
}

/** When a job starts, in words. `name` finds the name of the job before it. */
export function starts(
  job: { cron: string | null; after_id: string | null },
  name: (id: string) => string | undefined,
): string {
  if (job.after_id) return `After ${name(job.after_id) ?? "another job"}`;
  return job.cron ? inWords(job.cron) : "Only by hand";
}

/** A date and time in the time zone of the job. */
export const inZone = (iso: string, zone: string): string =>
  new Date(iso).toLocaleString("en-GB", { timeZone: zone, dateStyle: "medium", timeStyle: "short" });
