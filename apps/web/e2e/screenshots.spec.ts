// The pictures in docs/images: make screenshots
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { addOrders, addShop, openWorksheet, poster, rows, run, SHOP, stop } from "./helpers";

test.skip(!process.env.SCREENSHOTS, "only for make screenshots");
test.use({ viewport: { width: 1360, height: 800 }, deviceScaleFactor: 2 });

const SQL = `-- Orders and revenue of each city, live
SELECT
  city,
  COUNT(*) AS orders,
  SUM(amount) AS revenue,
  MAX(order_time) AS last_order
FROM orders
WHERE status <> 'cancelled'
GROUP BY city`;

for (const theme of ["light", "dark"] as const) {
  test(`pictures, ${theme}`, async ({ page, request }) => {
    test.setTimeout(300_000); // the first one starts all jobs, and waits for their numbers
    const shot = (name: string) => page.screenshot({ path: `../../docs/images/${name}-${theme}.png` });
    await page.emulateMedia({ colorScheme: theme });
    await addOrders(request);
    await openWorksheet(page, "Orders per city", SQL);
    await page.getByRole("button", { name: "orders", exact: true }).click();
    await run(page).click();
    await expect(rows(page)).toHaveCount(4);
    await page.waitForTimeout(4000); // so that changes have come in, and the slot shows as used
    await shot("worksheet");
    await stop(page).click();
    await page.goto("/tables/new");
    await page.getByLabel("Kafka topic", { exact: true }).selectOption({ value: "orders" });
    await expect(page.getByLabel("Time column")).toBeVisible();
    await shot("add-table");

    await page.goto("/functions/new");
    await page.getByLabel("Values").fill("130.5\n12\nnull");
    await page.getByRole("button", { name: "Run", exact: true }).click();
    await expect(page.getByRole("row", { name: "size_of(12)" })).toBeVisible();
    await page.setViewportSize({ width: 1360, height: 1060 }); // the results are below the form
    await shot("function");
    await page.setViewportSize({ width: 1360, height: 800 });

    const job = await runningJob(request);
    await page.goto(`/jobs/${job}`);
    await expect(page.getByRole("status").locator(".badge")).toHaveText("Running", { timeout: 60_000 });
    await shot("job");
    await page.getByRole("button", { name: "Deploy", exact: true }).click();
    await shot("deploy");

    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: /^Version 2/ }).click();
    await page.getByRole("button", { name: "Test version 2" }).click();
    await page.getByRole("button", { name: "Start the test" }).click();
    await expect(page.locator("details .badge").first()).toHaveText("Finished", { timeout: 60_000 });
    await shot("test");
    await page.getByRole("tab", { name: "Metrics" }).click();
    await expect(page.getByRole("img", { name: /^Rows per second/ })).toBeVisible({ timeout: 100_000 });
    await shot("metrics");

    const { batch, last } = await batchJob(request);
    await page.goto(`/batch/${batch}/runs/${last}`);
    await expect(page.getByRole("status").locator(".badge")).toHaveText("Succeeded", { timeout: 90_000 });
    await shot("batch-run");
    await page.goto(`/batch/${batch}/edit`);
    await expect(page.getByRole("status")).toContainText("Next:");
    await page.waitForTimeout(1000); // the check of the SQL
    await shot("batch-edit");

    await copies(request);
    await page.goto("/ingestion");
    const ready = page.getByRole("row", { name: /Running/ });
    await expect(ready).toHaveCount(2, { timeout: 60_000 });
    await addChange(page);
    await expect(page.getByRole("button", { name: "Has changed" })).toBeVisible();
    await shot("ingestion");

    await merged(request);
    await page.goto("/lake");
    await page.getByRole("button", { name: "lake_orders", exact: true }).click();
    await expect(page.getByRole("dialog").getByRole("cell", { name: /files? → / })).toBeVisible();
    await shot("lake");

    await troubles(request, page);
    await page.goto("/operations");
    await expect(page.getByRole("cell", { name: "Failed", exact: true }).first()).toBeVisible({ timeout: 60_000 });
    await shot("operations");
    await page.goto("/reviews");
    await expect(page.getByRole("article")).toBeVisible();
    await shot("reviews");
  });
}

/** The job "Orders per city" with two versions. The second test finds the one of the first. */
async function runningJob(request: APIRequestContext): Promise<string> {
  const found = await named(request, "jobs", "Orders per city");
  if (found) return found.id;
  const post = poster(request);
  const { columns } = await post("/jobs/plan", { sql: SQL });
  const table = { name: "orders_per_city", topic: "orders_per_city", columns, key_columns: ["city"] };
  const topics = await (await request.get("/api/v1/topics")).json();
  const create_topic = !topics.some((topic: { name: string }) => topic.name === table.topic);
  await post("/tables", { ...table, create_topic });
  const version = { sql: SQL.replace("WHERE status <> 'cancelled'\n", ""), output: table.name };
  const { id } = await post("/jobs", { ...version, name: "Orders per city", description: "For the city dashboard" });
  await post(`/jobs/${id}/versions`, { ...version, sql: SQL, note: "Leave out cancelled orders" });
  await post(`/jobs/${id}/deploy`, { version: 1, start: "earliest" });
  return id;
}

const named = async (request: APIRequestContext, kind: string, name: string) =>
  (await (await request.get(`/api/v1/${kind}`)).json()).find((one: { name: string }) => one.name === name);

const PER_TIER = `SELECT {{ day }}, c.tier, COUNT(*), SUM(o.amount)
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_time >= {{ start }} AND o.order_time < {{ end }}
GROUP BY c.tier`;

/** A daily job with four tasks, and one run of it. */
async function batchJob(request: APIRequestContext): Promise<{ batch: string; last: string }> {
  await addShop(request);
  const post = poster(request);
  const found = await named(request, "batch-jobs", "Daily tiers");
  if (found) return { batch: found.id, last: found.last_run.id };
  const task = (name: string, sql: string, ...depends_on: string[]) => ({
    name,
    sql,
    depends_on,
    output: "tier_daily",
  });
  const only = (where: string) =>
    `SELECT \`day\`, '${where}', SUM(orders), SUM(revenue) FROM tier_daily WHERE tier = 'gold' GROUP BY \`day\``;
  const { id } = await post("/batch-jobs", {
    name: "Daily tiers",
    description: "Orders and revenue of each customer tier",
    cron: "0 6 * * *",
    time_zone: "Asia/Ho_Chi_Minh",
    tasks: [
      task("per_tier", PER_TIER),
      task("best_tier", only("best"), "per_tier"),
      task("total", only("all"), "per_tier"),
      task("report", only("report"), "best_tier", "total"),
    ],
  });
  const [{ id: last }] = await post(`/batch-jobs/${id}/runs`, {});
  return { batch: id, last };
}

/** A batch job that fails, and a new version by an editor that waits for a review. */
async function troubles(request: APIRequestContext, page: Page) {
  if (await named(request, "batch-jobs", "Average basket")) return;
  const post = poster(request);
  const sql = "SELECT {{ day }}, tier, COUNT(*), CAST(MAX(1 / (customer_id - customer_id)) AS DECIMAL(20, 2))";
  const tasks = [{ name: "baskets", sql: `${sql}\nFROM customers\nGROUP BY tier`, output: "tier_daily" }];
  const { id } = await post("/batch-jobs", { name: "Average basket", retries: 0, tasks });
  await post(`/batch-jobs/${id}/runs`, {});

  const mai = {
    name: "Mai",
    email: "mai@example.com",
    team: "Data Team",
    role: "editor",
    password: "for-pictures-only",
  };
  await post("/people", mai);
  const other = await page
    .context()
    .browser()!
    .newContext({ storageState: undefined, baseURL: new URL(page.url()).origin });
  const as_mai = poster(other.request);
  await as_mai("/auth/sign-in", { email: mai.email, password: mai.password });
  const job = await named(request, "jobs", "Orders per city");
  const version = { sql: SQL.replace("<> 'cancelled'", "= 'delivered'"), output: "orders_per_city" };
  await as_mai(`/jobs/${job.id}/versions`, { ...version, note: "Count only what was delivered" });
  await other.close();
}

/** Two copies that run: customers of the shop, and orders from Kafka. */
async function copies(request: APIRequestContext) {
  if (await named(request, "jobs", "Copy lake_customers")) return;
  const post = poster(request);
  const [shop] = await (await request.get("/api/v1/connections")).json();
  const headers = { "X-Requested-With": "tests" };
  await request.put(`/api/v1/connections/${shop.id}`, {
    headers,
    data: { ...SHOP, password: undefined, follow: true },
  });
  const customers = await (await request.get(`/api/v1/connections/${shop.id}/tables/customers`)).json();
  const { columns } = await (await request.get("/api/v1/topics/orders/preview")).json();
  const { key_columns } = customers;
  const sources = [
    { connection_id: shop.id, database_table: "customers", columns: customers.columns, key_columns },
    { topic: "orders", columns, description: "Every order, for reports" },
  ];
  for (const source of sources) {
    const name = `lake_${source.topic ?? source.database_table}`;
    const { job } = await post("/ingestions", { ...source, name });
    await post(`/jobs/${job.id}/deploy`, { version: 1, start: "earliest" });
  }
}

/** The small files of the copied orders have been merged once. */
async function merged(request: APIRequestContext) {
  const last = async () => (await named(request, "lake", "lake_orders")).last_run;
  if (!(await last())) {
    await new Promise((later) => setTimeout(later, 15_000)); // so that there are some files
    await poster(request)(`/lake/${(await named(request, "lake", "lake_orders")).id}/runs`, { action: "merge" });
  }
  await expect.poll(async () => (await last()).status, { timeout: 60_000 }).toBe("succeeded");
}

/** The page as it is when a column of the customers is gone. Only in the browser: the source stays as it is. */
async function addChange(page: Page) {
  const note = "Paused, because the source has changed: tier is gone";
  await page.route("**/api/v1/ingestions", async (route) => {
    const list = await (await route.fetch()).json();
    const copy = list.find((one: { table: string }) => one.table === "lake_customers");
    copy.changes = [{ text: "tier is gone", breaks: true, type: null }];
    Object.assign(copy.job.deployment, { status: "stopped", note });
    await route.fulfill({ json: list });
  });
}
