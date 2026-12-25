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

export const editor = (page: Page) => page.getByRole("textbox", { name: /^SQL of/ });
export const rows = (page: Page) => page.getByRole("region", { name: "Rows" }).locator("tbody tr");
export const run = (page: Page) => page.getByRole("button", { name: "Run", exact: true });
export const stop = (page: Page) => page.getByRole("button", { name: "Stop", exact: true });
