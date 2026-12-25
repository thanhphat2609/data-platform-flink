// Sign in once, and start with an empty platform.
import { request, type FullConfig } from "@playwright/test";

const ADMIN = {
  email: process.env.ADMIN_EMAIL ?? "admin@example.com",
  password: process.env.ADMIN_PASSWORD ?? "local-only-password",
};

export default async function setup(config: FullConfig) {
  const { baseURL, storageState } = config.projects[0].use;
  const api = await request.newContext({ baseURL, extraHTTPHeaders: { "X-Requested-With": "tests" } });
  const signedIn = await api.post("/api/v1/auth/sign-in", { data: ADMIN });
  if (!signedIn.ok()) throw new Error(`Cannot sign in: ${signedIn.status()} ${await signedIn.text()}`);
  for (const kind of ["worksheets", "tables"])
    for (const { id } of await (await api.get(`/api/v1/${kind}`)).json()) await api.delete(`/api/v1/${kind}/${id}`);
  await api.storageState({ path: storageState as string });
  await api.dispose();
}
