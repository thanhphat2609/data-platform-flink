// The files of the tables in the lake. Dates are ISO texts.
import type { RunStatus } from "./types";

/** The files of a table of the lake. */
export interface TableSize {
  files: number;
  bytes: number;
  rows: number; // as stored: replaced rows are in it until the files are merged
  delete_files: number;
  deletes: number; // rows that do not count any more
  versions: number;
}
export type MaintenanceAction = "merge" | "expire" | "clean";
export interface MaintenanceRun {
  id: string;
  action: MaintenanceAction;
  status: RunStatus;
  asked_by: string | null; // null: the platform
  created_at: string;
  started_at: string | null;
  ended_at: string | null;
  before: TableSize | null;
  after: TableSize | null;
  deleted_files: number | null;
  note: string;
}
export interface LakeTable {
  id: string;
  name: string;
  description: string;
  team: string;
  size: TableSize | null; // null: not measured yet
  measured_at: string | null;
  last_run: MaintenanceRun | null;
}
