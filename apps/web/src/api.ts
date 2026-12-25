// The one place that talks to the API. The browser sends its session cookie by itself.
import type * as T from "./types";
import type * as L from "./types.lake";
import type * as O from "./types.operations";

export type * from "./types";
export type * from "./types.lake";
export type * from "./types.operations";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Fired when the API says that nobody is signed in, so that the app shows the sign-in page. */
export const SIGNED_OUT = "dpf:signed-out";

async function call<R>(method: string, path: string, body?: unknown): Promise<R> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      "X-Requested-With": "data-platform-flink", // a form on another site cannot send this
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new Event(SIGNED_OUT));
    throw new ApiError(response.status, await reason(response));
  }
  return response.status === 204 ? (undefined as R) : response.json();
}

async function reason(response: Response): Promise<string> {
  try {
    const { detail } = await response.json();
    return typeof detail === "string" ? detail : detail[0].msg.replace(/^Value error, /, "");
  } catch {
    return response.statusText;
  }
}

export const api = {
  signIn: (email: string, password: string) => call<T.Person>("POST", "/auth/sign-in", { email, password }),
  signOut: () => call<void>("POST", "/auth/sign-out"),
  me: () => call<T.Person>("GET", "/auth/me"),
  changePassword: (old: string, password: string) => call<void>("POST", "/auth/password", { old, new: password }),

  tables: () => call<T.StreamTable[]>("GET", "/tables"),
  createTable: (table: T.TableInput & { create_topic?: boolean }) => call<T.StreamTable>("POST", "/tables", table),
  changeTable: (id: string, table: T.TableInput) => call<T.StreamTable>("PUT", `/tables/${id}`, table),
  deleteTable: (id: string) => call<void>("DELETE", `/tables/${id}`),
  topics: () => call<T.Topic[]>("GET", "/topics"),
  previewTopic: (name: string) => call<T.TopicPreview>("GET", `/topics/${encodeURIComponent(name)}/preview`),

  worksheets: () => call<T.Worksheet[]>("GET", "/worksheets"),
  createWorksheet: (name: string, sql: string) => call<T.Worksheet>("POST", "/worksheets", { name, sql }),
  changeWorksheet: (id: string, change: { name?: string; sql?: string }) =>
    call<T.Worksheet>("PATCH", `/worksheets/${id}`, change),
  deleteWorksheet: (id: string) => call<void>("DELETE", `/worksheets/${id}`),

  check: (sql: string) => call<{ problem: T.Problem | null }>("POST", "/queries/check", { sql }),
  run: (sql: string, read_from: T.ReadFrom) => call<T.Query>("POST", "/queries", { sql, read_from }),
  /** The rows now, or undefined when nothing changed since `version`. */
  query: (id: string, version: number) => call<T.Query | undefined>("GET", `/queries/${id}?version=${version}`),
  stopQuery: (id: string) => call<T.Query>("POST", `/queries/${id}/stop`),
  history: () => call<T.HistoryItem[]>("GET", "/queries"),

  jobs: () => call<T.JobLine[]>("GET", "/jobs"),
  job: (id: string) => call<T.Job>("GET", `/jobs/${id}`),
  createJob: (job: T.JobInput) => call<T.Job>("POST", "/jobs", job),
  addVersion: (id: string, version: T.VersionInput) => call<T.Job>("POST", `/jobs/${id}/versions`, version),
  deleteJob: (id: string) => call<void>("DELETE", `/jobs/${id}`),
  deployJob: (id: string, deploy: T.DeployInput) => call<T.Job>("POST", `/jobs/${id}/deploy`, deploy),
  stopJob: (id: string) => call<T.Job>("POST", `/jobs/${id}/stop`),
  jobLog: (id: string) => call<{ lines: string[] }>("GET", `/jobs/${id}/log`),
  trials: (id: string) => call<O.Trial[]>("GET", `/jobs/${id}/trials`),
  startTrial: (id: string, version: number, read_from: T.ReadFrom) =>
    call<O.Trial>("POST", `/jobs/${id}/trials`, { version, read_from }),
  stopTrial: (id: string) => call<O.Trial>("POST", `/jobs/${id}/trials/stop`),
  planJob: ({ sql, python }: T.Code) => call<T.Plan>("POST", "/jobs/plan", { sql, python }),
  checkJob: ({ sql, python }: T.Code, output: string) =>
    call<{ problem: T.Problem | null }>("POST", "/jobs/check", { sql, python, output }),

  ingestions: () => call<L.Ingestion[]>("GET", "/ingestions"),
  createIngestion: (source: T.TableInput) => call<L.Ingestion>("POST", "/ingestions", source),
  acceptChanges: (job: string) => call<L.Ingestion>("POST", `/ingestions/${job}/accept`),

  lake: () => call<L.LakeTable[]>("GET", "/lake"),
  maintenance: (table: string) => call<L.MaintenanceRun[]>("GET", `/lake/${table}/runs`),
  lookAfter: (table: string, action: L.MaintenanceAction) =>
    call<L.MaintenanceRun>("POST", `/lake/${table}/runs`, { action }),

  functions: () => call<T.FunctionLine[]>("GET", "/functions"),
  function: (name: string) => call<T.PythonFunction>("GET", `/functions/${name}`),
  createFunction: (made: T.FunctionInput & { name: string }) => call<T.PythonFunction>("POST", "/functions", made),
  changeFunction: (name: string, change: T.FunctionInput) =>
    call<T.PythonFunction>("PUT", `/functions/${name}`, change),
  deleteFunction: (name: string) => call<void>("DELETE", `/functions/${name}`),
  tryFunction: (name: string, code: string, rows: unknown[][]) =>
    call<T.Tried>("POST", "/functions/try", { name, code, rows }),

  connections: () => call<T.Connection[]>("GET", "/connections"),
  createConnection: (connection: T.ConnectionInput & { password: string }) =>
    call<T.Connection>("POST", "/connections", connection),
  /** Without a password, the old one stays. */
  changeConnection: (id: string, connection: T.ConnectionInput & { password?: string }) =>
    call<T.Connection>("PUT", `/connections/${id}`, connection),
  deleteConnection: (id: string) => call<void>("DELETE", `/connections/${id}`),
  databaseTables: (id: string) => call<string[]>("GET", `/connections/${id}/tables`),
  databaseTable: (id: string, name: string) =>
    call<T.DatabaseTable>("GET", `/connections/${id}/tables/${encodeURIComponent(name)}`),

  batchJobs: () => call<T.BatchJobInList[]>("GET", "/batch-jobs"),
  batchJob: (id: string) => call<T.BatchJob>("GET", `/batch-jobs/${id}`),
  createBatchJob: (job: T.BatchJobInput) => call<T.BatchJob>("POST", "/batch-jobs", job),
  changeBatchJob: (id: string, job: T.BatchJobInput) => call<T.BatchJob>("PUT", `/batch-jobs/${id}`, job),
  deleteBatchJob: (id: string) => call<void>("DELETE", `/batch-jobs/${id}`),
  pauseBatchJob: (id: string, paused: boolean) => call<T.BatchJob>("POST", `/batch-jobs/${id}/pause`, { paused }),
  startRuns: (id: string, days: { first_day?: string; last_day?: string }) =>
    call<T.RunLine[]>("POST", `/batch-jobs/${id}/runs`, days),
  nextTimes: (cron: string, zone: string) =>
    call<string[]>("GET", `/batch-jobs/next-times?${new URLSearchParams({ cron, time_zone: zone })}`),
  planTask: (sql: string, time_zone: string) => call<T.Plan>("POST", "/batch-jobs/plan", { sql, time_zone }),
  checkTask: (sql: string, output: string, time_zone: string) =>
    call<{ problem: T.Problem | null }>("POST", "/batch-jobs/check", { sql, output, time_zone }),
  batchRun: (id: string) => call<T.Run>("GET", `/runs/${id}`),
  cancelRun: (id: string) => call<T.Run>("POST", `/runs/${id}/cancel`),
  runAgain: (id: string) => call<T.Run>("POST", `/runs/${id}/again`),
  taskLog: (id: string, task: string) =>
    call<{ lines: string[] }>("GET", `/runs/${id}/log?${new URLSearchParams({ task })}`),

  liveCluster: () => call<O.Cluster>("GET", "/cluster/live"),
  jobsCluster: () => call<O.Cluster>("GET", "/cluster/jobs"),
  pythonCluster: () => call<O.Cluster>("GET", "/cluster/python"),
  samples: (job: string, hours: number) => call<O.Sample[]>("GET", `/jobs/${job}/samples?hours=${hours}`),
  advice: () => call<O.JobAdvice[]>("GET", "/advice"),
  trouble: () => call<O.Trouble[]>("GET", "/trouble"),
  alerts: () => call<O.Alert[]>("GET", "/alerts"),
  alertChannels: () => call<O.AlertChannel[]>("GET", "/alert-channels"),
  addAlertChannel: (channel: { name: string; team: string | null; url: string }) =>
    call<O.AlertChannel>("POST", "/alert-channels", channel),
  deleteAlertChannel: (id: string) => call<void>("DELETE", `/alert-channels/${id}`),

  reviews: () => call<O.Review[]>("GET", "/reviews"),
  decide: ({ kind, job_id, number }: O.Review, approve: boolean, note: string) =>
    call<void>("POST", `/reviews/${kind}/${job_id}/${number}`, { approve, note }),
  audit: (search: string, before?: number) =>
    call<O.AuditEvent[]>("GET", `/audit?${new URLSearchParams({ search, ...(before && { before: `${before}` }) })}`),

  people: () => call<T.Person[]>("GET", "/people"),
  addPerson: (person: T.PersonInput & { email: string; password: string }) => call<T.Person>("POST", "/people", person),
  changePerson: (id: string, person: T.PersonInput) => call<T.Person>("PUT", `/people/${id}`, person),
  resetPassword: (id: string, password: string) => call<void>("POST", `/people/${id}/password`, { password }),
  deletePerson: (id: string) => call<void>("DELETE", `/people/${id}`),
};
