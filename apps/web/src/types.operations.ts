// What the API sends and takes for those who look after the platform. Dates are ISO texts.
import type { ReadFrom } from "./types";

export interface Cluster {
  workers: number;
  slots: number;
  free_slots: number;
}

export interface Sample {
  at: string;
  read_per_second: number;
  written_per_second: number;
  waiting: number;
  busy_percent: number;
}

export interface Trouble {
  name: string;
  team: string;
  page: string;
  status: "failed" | "restarting";
  note: string;
}
export interface Alert {
  id: string;
  at: string;
  team: string;
  text: string;
  page: string;
  problem: string; // why a channel did not get it
}
export interface AlertChannel {
  id: string;
  name: string;
  team: string | null; // null: the alerts of all teams
  created_by: string;
}

export interface Review {
  kind: "job" | "batch";
  job_id: string;
  job_name: string;
  team: string;
  number: number;
  note: string;
  created_by: string;
  created_at: string;
  before: string;
  after: string;
  tested: string | null; // what its last test has shown
}

export type Row = Record<string, unknown>;
/** What two versions have made of the same input. Without a key, a changed row is a missing one and a new one. */
export interface Difference {
  rows: number;
  same: number;
  changed: number;
  missing: number;
  added: number;
  columns: Record<string, number>; // in how many rows each one has changed
  new_columns: string[];
  gone_columns: string[];
  examples: { old: Row | null; new: Row | null }[];
}
export interface Trial {
  id: string;
  version: number;
  against: number | null;
  read_from: ReadFrom;
  status: "running" | "stopping" | "finished" | "failed" | "stopped";
  words: string;
  state_fits: boolean | null; // null: not tried, and state_note says why
  state_note: string;
  result: Difference | null;
  started_by: string;
  started_at: string;
  ended_at: string | null;
}

export interface JobAdvice {
  job_id: string;
  name: string;
  team: string;
  parallelism: number;
  kind: "wait" | "fine" | "more" | "fewer" | "look";
  text: string;
  better: number | null;
}

export interface AuditEvent {
  id: number;
  at: string;
  who: string;
  action: string;
  thing: string;
  detail: string;
}
