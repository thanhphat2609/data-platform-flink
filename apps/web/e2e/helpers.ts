import { expect, type APIRequestContext, type Page } from "@playwright/test";

const headers = { "X-Requested-With": "tests" };

/** The table "orders", as the form would save it. Does nothing when it is there. */
export async function addOrders(request: APIRequestContext) {
  const { columns } = await (await request.get("/api/v1/topics/orders/preview")).json();
  const data = {
    name: "orders",
    description: "Food orders, 5 every second",
    topic: "orders",
    columns,
    time_column: "order_time",
  };
  const answer = await request.post("/api/v1/tables", { headers, data });
  expect([201, 409]).toContain(answer.status());
}

/** Open a new worksheet with this SQL in it. */
export async function openWorksheet(page: Page, name: string, sql: string) {
  const answer = await page.request.post("/api/v1/worksheets", { headers, data: { name, sql } });
  await page.goto(`/worksheets/${(await answer.json()).id}`);
  await expect(editor(page)).toBeVisible();
}

export const editor = (page: Page) => page.getByRole("textbox", { name: /^(SQL|Python) of/ });

/** Replace the text of the editor. Again if names of tables arrived just then: they reset what is selected. */
export async function write(page: Page, text: string) {
  await expect(async () => {
    await editor(page).fill(text);
    await expect(editor(page)).toHaveText(text, { useInnerText: true, timeout: 1000 });
  }).toPass({ timeout: 15_000 });
}

export const rows = (page: Page) => page.getByRole("region", { name: "Rows" }).locator("tbody tr");
export const run = (page: Page) => page.getByRole("button", { name: "Run", exact: true });
export const stop = (page: Page) => page.getByRole("button", { name: "Stop", exact: true });

/** The sample database, as the connection "Shop". */
export const SHOP = {
  name: "Shop",
  kind: "mysql",
  host: process.env.DPF_TEST_MYSQL ?? "mysql",
  port: 3306,
  database: "shop",
  username: "platform",
  password: "local-only",
  tls: "trust",
};

/** The connection "Shop", and its tables "customers" and "tier_daily". Does nothing when they are there. */
export async function addShop(request: APIRequestContext) {
  const get = async (path: string) => (await request.get(`/api/v1${path}`)).json();
  const post = (path: string, data: object) => request.post(`/api/v1${path}`, { headers, data });
  expect([201, 409]).toContain((await post("/connections", SHOP)).status());
  const { id } = (await get("/connections")).find((one: { name: string }) => one.name === SHOP.name);
  for (const name of ["customers", "tier_daily"]) {
    const { columns, key_columns } = await get(`/connections/${id}/tables/${name}`);
    const table = { name, connection_id: id, database_table: name, columns, key_columns };
    expect([201, 409]).toContain((await post("/tables", table)).status());
  }
}

/** Send something to the API, and give its answer. */
export const poster = (request: APIRequestContext) => async (path: string, data: object) =>
  (await request.post(`/api/v1${path}`, { headers, data })).json();

/** On the page of a job. The tests after this one need its slots. */
export async function stopJob(page: Page) {
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await expect(page.getByRole("status").locator(".badge")).toHaveText("Stopped", { timeout: 60_000 });
}
