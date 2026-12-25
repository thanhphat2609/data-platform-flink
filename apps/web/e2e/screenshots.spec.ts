// The pictures in docs/images: make screenshots
import { expect, test, type APIRequestContext } from "@playwright/test";
import { addOrders, openWorksheet, rows, run, stop } from "./helpers";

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
    await page.getByLabel("Kafka topic").selectOption({ value: "orders" });
    await expect(page.getByLabel("Time column")).toBeVisible();
    await shot("add-table");

    const job = await runningJob(request);
    await page.goto(`/jobs/${job}`);
    await expect(page.getByRole("status").locator(".badge")).toHaveText("Running", { timeout: 60_000 });
    await shot("job");
    await page.getByRole("button", { name: "Deploy", exact: true }).click();
    await shot("deploy");
  });
}

/** The job "Orders per city" with two versions. The second test finds the one of the first. */
async function runningJob(request: APIRequestContext): Promise<string> {
  const [found] = await (await request.get("/api/v1/jobs")).json();
  if (found) return found.id;
  const post = async (path: string, data: object) =>
    (await request.post(`/api/v1${path}`, { headers: { "X-Requested-With": "tests" }, data })).json();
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
