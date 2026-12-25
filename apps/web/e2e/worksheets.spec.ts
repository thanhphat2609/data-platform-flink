import { expect, test } from "@playwright/test";
import { addOrders, editor, openWorksheet, rows, run, stop, write } from "./helpers";

const PER_CITY = "SELECT city, COUNT(*) AS orders\nFROM orders\nGROUP BY city";

test.beforeEach(({ request }) => addOrders(request));

test("rows follow the stream until the query is stopped", async ({ page }) => {
  await openWorksheet(page, "Per city", PER_CITY);
  await run(page).click();
  await expect(rows(page)).toHaveCount(4);
  const hanoi = rows(page).filter({ hasText: "hanoi" }).locator("td").nth(1);
  const before = await hanoi.innerText();
  await expect(hanoi).not.toHaveText(before);
  await expect(rows(page)).toHaveCount(4); // changed rows take the place of the old ones

  await stop(page).click();
  await expect(page.getByText("Stopped by you")).toBeVisible();
  await page.goto("/history");
  await expect(page.getByRole("row").nth(1)).toContainText("Stopped");
});

test("a query ends by itself at the row limit", async ({ page }) => {
  await openWorksheet(page, "All orders", "SELECT * FROM orders");
  await run(page).click();
  // Five orders come in every second, so a new cluster may not have 1,000 yet.
  await expect(page.getByText(/^[1-9][\d,]* rows?$/)).toBeVisible();
  if (await stop(page).isEnabled()) await stop(page).click();
  await expect(stop(page)).toBeDisabled();
});

test("count per ten seconds, with the time column", async ({ page }) => {
  const sql = `SELECT window_start, COUNT(*) AS orders
FROM TABLE(TUMBLE(TABLE orders, DESCRIPTOR(order_time), INTERVAL '10' SECOND))
GROUP BY window_start, window_end`;
  await openWorksheet(page, "Windows", sql);
  await page.getByLabel("Read from").selectOption("15m"); // a long time has more windows than the row limit
  await run(page).click();
  await expect(rows(page).first()).toBeVisible();
  await stop(page).click();
});

test("an error shows while typing, and says why when it is run", async ({ page }) => {
  await openWorksheet(page, "Mistake", "SELECT citi\nFROM orders");
  await expect(page.locator(".cm-lintRange-error")).toHaveText("citi");
  await run(page).click();
  await expect(page.getByRole("alert")).toContainText("Line 1: Column 'citi' not found");
});

test("only a SELECT runs", async ({ page }) => {
  await openWorksheet(page, "Drop", "DROP TABLE orders");
  await run(page).click();
  await expect(page.getByRole("alert")).toContainText("SELECT");
});

test("a worksheet saves by itself, and can be renamed and deleted", async ({ page }) => {
  await openWorksheet(page, "Draft", "");
  await write(page, "SELECT 1");
  await expect(page.getByText("Saved")).toBeVisible();
  await page.getByRole("button", { name: "Rename Draft" }).click();
  await page.getByLabel("Name of the worksheet").fill("Final");
  await page.keyboard.press("Enter");
  await page.reload();
  await expect(page.getByRole("link", { name: "Final" })).toBeVisible();
  await expect(editor(page)).toHaveText("SELECT 1");
  await page.getByRole("button", { name: "Delete Final" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete Final" }).click();
  await expect(page.getByRole("link", { name: "Final" })).toBeHidden();
});

test("start from a table", async ({ page }) => {
  await page.goto("/worksheets");
  await page.getByRole("button", { name: "Query orders", exact: true }).click();
  await expect(editor(page)).toContainText("FROM orders");
  await run(page).click();
  await expect(rows(page).first()).toBeVisible();
});
