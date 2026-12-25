// What the API sends and takes. Dates are ISO texts.
export interface Person {
  id: string;
  email: string;
  name: string;
  role: Role;
  team: string;
}
export type Role = "viewer" | "editor" | "admin";
export interface PersonInput {
  name: string;
  role: Role;
  team: string;
}

/** Something that belongs to a team. */
export interface Owned {
  team: string;
}
export interface Reviewed {
  review: "waiting" | "approved" | "refused";
  reviewed_by: string | null;
  review_note: string;
}

export interface Column {
  name: string;
  type: string;
}

export interface TableInput {
  name: string;
  description: string;
  lake: boolean; // this, or the next one, or the next two
  topic: string | null;
  connection_id: string | null;
  database_table: string | null;
  columns: Column[];
  time_column: string | null;
  late_seconds: number;
  key_columns: string[];
}
export interface StreamTable extends TableInput, Owned {
  id: string;
  created_by: string;
  updated_at: string;
}
export interface Topic {
  name: string;
  tables: string[];
}
export interface TopicPreview {
  columns: Column[];
  messages: string[];
}

export interface Worksheet {
  id: string;
  name: string;
  sql: string;
  updated_at: string;
}

export type ReadFrom = "earliest" | "latest" | "15m" | "1h" | "24h";
export type QueryStatus = "starting" | "running" | "finished" | "stopped" | "failed";

export interface Problem {
  message: string;
  line: number | null;
  column: number | null;
}
export interface Query {
  id: string;
  status: QueryStatus;
  note: string;
  error: Problem | null;
  columns: Column[];
  rows: unknown[][];
  changes: number;
  version: number;
  started_at: string;
  ended_at: string | null;
}
export interface HistoryItem {
  id: string;
  sql: string;
  status: QueryStatus;
  note: string;
  row_count: number;
  started_at: string;
  ended_at: string | null;
}

export type JobStatus = "starting" | "running" | "restarting" | "stopping" | "stopped" | "finished" | "failed";

/** SQL or Python: one of the two is empty. */
export interface Code {
  sql: string;
  python: string;
}
export interface VersionInput extends Code {
  output: string;
  parallelism: number;
  forget_after_days: number;
  note: string;
}
export interface JobInput extends VersionInput {
  name: string;
  description: string;
}
export interface JobVersion extends VersionInput, Reviewed {
  number: number;
  functions: Record<string, number>; // the Python functions that it calls, with their versions
  created_by: string;
  created_at: string;
}
export interface Deployment {
  id: string;
  version: number;
  cluster: "jobs" | "python";
  status: JobStatus;
  note: string;
  started_from: string;
  flink_job_id: string | null;
  state_at: string | null;
  state_bytes: number | null;
  started_by: string;
  started_at: string;
  ended_at: string | null;
}
export interface JobLine extends Owned {
  id: string;
  name: string;
  description: string;
  created_by: string;
  newest_version: JobVersion;
  deployment: Deployment | null;
}
export interface Job extends JobLine {
  versions: JobVersion[];
  deployments: Deployment[];
  busy: boolean;
}
export interface DeployInput {
  version: number;
  start: "state" | ReadFrom;
  state_of?: string;
}
export interface Plan {
  columns: Column[];
  updates: boolean;
}

export interface FunctionInput {
  description: string;
  code: string;
}
export interface FunctionVersion {
  number: number;
  code: string;
  created_by: string;
  created_at: string;
}
export interface FunctionLine extends Owned {
  name: string;
  description: string;
  created_by: string;
  newest_version: FunctionVersion;
}
export interface PythonFunction extends FunctionLine {
  versions: FunctionVersion[];
  used_by: string[]; // names of jobs
}
export interface Tried {
  rows: unknown[];
  printed: string;
  problem: Problem | null;
}

export interface ConnectionInput {
  name: string;
  kind: "mysql" | "sqlserver";
  host: string;
  port: number;
  database: string;
  username: string;
  tls: "verify" | "trust";
  follow: boolean; // streaming jobs follow the changes of its tables
}
export interface Connection extends ConnectionInput {
  id: string;
  created_by: string;
}
export interface DatabaseTable {
  columns: Column[];
  key_columns: string[];
  skipped: string[];
}

export type RunStatus = "queued" | "waiting" | "running" | "succeeded" | "failed" | "skipped" | "cancelled";

export interface Task {
  name: string;
  sql: string;
  output: string;
  depends_on: string[];
  parallelism: number;
  replace: boolean; // the results take the place of all rows of the table
}
export interface BatchJobInput {
  name: string;
  description: string;
  cron: string | null;
  time_zone: string;
  after_id: string | null;
  retries: number;
  retry_minutes: number;
  max_minutes: number;
  tasks: Task[];
}
export interface RunLine {
  id: string;
  version: number;
  status: RunStatus;
  started_by: string;
  period_start: string;
  period_end: string;
  created_at: string;
  started_at: string | null;
  ended_at: string | null;
}
export interface BatchJobLine extends Owned {
  id: string;
  name: string;
  description: string;
  cron: string | null;
  time_zone: string;
  after_id: string | null;
  paused: boolean;
  next_at: string | null;
  created_by: string;
}
export interface BatchJobInList extends BatchJobLine {
  last_run: RunLine | null;
}
export interface BatchVersion extends Reviewed {
  number: number;
  tasks: Task[];
  created_by: string;
  created_at: string;
}
export interface BatchJob extends BatchJobLine {
  retries: number;
  retry_minutes: number;
  max_minutes: number;
  versions: BatchVersion[];
  runs: RunLine[];
}
export interface TaskRun {
  name: string;
  status: RunStatus;
  note: string;
  attempt: number;
  flink_job_id: string | null;
  started_at: string | null;
  ended_at: string | null;
}
export interface Run extends RunLine, Owned {
  job_id: string;
  job_name: string;
  time_zone: string;
  tasks: Task[];
  task_runs: TaskRun[];
}
