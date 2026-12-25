// The one place that talks to the API. The browser sends its session cookie by itself.
import type * as T from "./types";

export type * from "./types";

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
  planJob: (sql: string) => call<T.Plan>("POST", "/jobs/plan", { sql }),
  checkJob: (sql: string, output: string) =>
    call<{ problem: T.Problem | null }>("POST", "/jobs/check", { sql, output }),

  liveCluster: () => call<T.Cluster>("GET", "/cluster/live"),
};
