// What the API sends and takes. Dates are ISO texts.
export interface Person {
  id: string;
  email: string;
  name: string;
}

export interface Column {
  name: string;
  type: string;
}

export interface TableInput {
  name: string;
  description: string;
  topic: string;
  columns: Column[];
  time_column: string | null;
  late_seconds: number;
}
export interface StreamTable extends TableInput {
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

export interface Cluster {
  workers: number;
  slots: number;
  free_slots: number;
}
