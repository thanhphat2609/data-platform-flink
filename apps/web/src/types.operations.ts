// What the API sends and takes for those who look after the platform. Dates are ISO texts.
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
}

export interface AuditEvent {
  id: number;
  at: string;
  who: string;
  action: string;
  thing: string;
  detail: string;
}
