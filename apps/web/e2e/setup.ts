// Sign in once, and start with an empty platform.
import { request, type APIRequestContext, type FullConfig } from "@playwright/test";

const ADMIN = {
  email: process.env.ADMIN_EMAIL ?? "admin@example.com",
  password: process.env.ADMIN_PASSWORD ?? "local-only-password",
};

export default async function setup(config: FullConfig) {
  const { baseURL, storageState } = config.projects[0].use;
  const api = await request.newContext({ baseURL, extraHTTPHeaders: { "X-Requested-With": "tests" } });
  const signedIn = await api.post("/api/v1/auth/sign-in", { data: ADMIN });
  if (!signedIn.ok()) throw new Error(`Cannot sign in: ${signedIn.status()} ${await signedIn.text()}`);
  await Promise.all([stopJobs(api), clearBatchJobs(api)]);
  for (const kind of ["worksheets", "jobs", "tables", "connections"])
    for (const { id } of await (await api.get(`/api/v1/${kind}`)).json()) await api.delete(`/api/v1/${kind}/${id}`);
  for (const { name } of await (await api.get("/api/v1/functions")).json())
    await api.delete(`/api/v1/functions/${name}`);
  const me = await signedIn.json();
  for (const { id } of await (await api.get("/api/v1/people")).json())
    if (id !== me.id) await api.delete(`/api/v1/people/${id}`);
  await api.storageState({ path: storageState as string });
  await api.dispose();
}

/** A running job cannot be deleted, and neither can one that another job follows: so again until none is left. */
async function clearBatchJobs(api: APIRequestContext) {
  const jobs = async () => (await api.get("/api/v1/batch-jobs")).json();
  for (let look = 0; look < 60 && (await jobs()).length; look += 1) {
    for (const { id, last_run } of await jobs()) {
      if (last_run) await api.post(`/api/v1/runs/${last_run.id}/cancel`);
      await api.delete(`/api/v1/batch-jobs/${id}`);
    }
    await new Promise((wait) => setTimeout(wait, 500));
  }
}

async function stopJobs(api: APIRequestContext) {
  const running = async () =>
    (await (await api.get("/api/v1/jobs")).json()).filter(
      (job: { deployment?: { ended_at: string | null } }) => job.deployment && !job.deployment.ended_at,
    );
  for (const { id } of await running()) await api.post(`/api/v1/jobs/${id}/stop`);
  for (let look = 0; look < 60 && (await running()).length; look += 1)
    await new Promise((wait) => setTimeout(wait, 500));
}
