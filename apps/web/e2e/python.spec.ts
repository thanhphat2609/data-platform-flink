import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { addOrders, editor, openWorksheet, rows, run } from "./helpers";

const NOW = Date.now(); // new names each time, because Kafka keeps the topics
const SIZES = `sizes_${NOW}`;
const LARGE = `large_orders_${NOW}`;

const SIZE_OF = `from pyflink.table.udf import udf


@udf(result_type="STRING")
def size_of(amount):
    return "large" if amount > 20 else "small"
`;
const PER_SIZE = "SELECT size_of(amount) AS size, COUNT(*) AS orders FROM orders GROUP BY size_of(amount)";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const badge = (page: Page) => page.getByRole("status").locator(".badge");

async function addTable(request: APIRequestContext, name: string, columns: object[], key_columns: string[]) {
  const answer = await request.post("/api/v1/tables", {
    headers: { "X-Requested-With": "tests" },
    data: { name, topic: name, create_topic: true, columns, key_columns },
  });
  expect(answer.status(), await answer.text()).toBe(201);
}

async function deploy(page: Page, version: number) {
  await button(page, "Deploy").click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: `Deploy version ${version}` })
    .click();
  await expect(badge(page)).toHaveText("Running", { timeout: 90_000 });
}

async function resultsAre(page: Page, table: string, some: RegExp) {
  await openWorksheet(page, "Results", `SELECT * FROM ${table}`);
  await run(page).click();
  await expect(rows(page).filter({ hasText: some }).first()).toBeVisible({ timeout: 60_000 });
}

async function stopJob(page: Page, name: string) {
  await page.goto("/jobs");
  await page.getByRole("link", { name, exact: true }).click();
  await button(page, "Stop").click();
  await expect(badge(page)).toHaveText("Stopped", { timeout: 60_000 });
}

test("a Python function: try it, save it, and call it in a job", async ({ page, request }) => {
  test.setTimeout(240_000);
  await addOrders(request);
  const columns = [
    { name: "size", type: "STRING" },
    { name: "orders", type: "BIGINT" },
  ];
  await addTable(request, SIZES, columns, ["size"]);

  await test.step("a mistake shows with its line", async () => {
    await page.goto("/functions/new");
    await editor(page).fill(SIZE_OF.replace("amount > 20", "amont > 20"));
    await page.getByLabel("Values").fill("30\n5");
    await button(page, "Run").click();
    await expect(page.getByRole("alert")).toContainText("line 6: NameError");
  });

  await test.step("it gives the right values, and is saved", async () => {
    await editor(page).fill(SIZE_OF);
    await button(page, "Run").click();
    await expect(page.getByRole("row", { name: "size_of(30)" })).toContainText('"large"');
    await expect(page.getByRole("row", { name: "size_of(5)" })).toContainText('"small"');
    await button(page, "Save function").click();
    await expect(page.getByRole("link", { name: "size_of" })).toBeVisible({ timeout: 30_000 });
  });

  await test.step("a worksheet says where it runs", async () => {
    await openWorksheet(page, "Sizes", PER_SIZE);
    await run(page).click();
    await expect(page.getByText(/size_of is a Python function/).first()).toBeVisible();
  });

  await test.step("a job calls it", async () => {
    await button(page, "Save as job").click();
    await page.getByLabel("Name", { exact: true }).fill("Order sizes");
    await page.getByLabel("Write the results to").selectOption(SIZES);
    await button(page, "Save job").click();
    await expect(page.getByRole("heading", { name: "Order sizes" })).toBeVisible({ timeout: 60_000 });
    await deploy(page, 1);
    await page.getByRole("tab", { name: "Versions" }).click();
    await expect(page.getByText("Calls size_of (version 1)")).toBeVisible();
  });

  await resultsAre(page, SIZES, /large/);
  await page.goto("/functions/size_of");
  await expect(page.getByText("Called by: Order sizes")).toBeVisible();
  await stopJob(page, "Order sizes");
});

test("a whole job in Python", async ({ page, request }) => {
  test.setTimeout(240_000);
  await addOrders(request);
  await page.goto("/jobs/new");
  await page.getByLabel("Name", { exact: true }).fill("Large orders");
  await page.getByLabel("Python", { exact: true }).check();
  await expect(editor(page)).toContainText("def job(t_env");
  const code = `def job(t_env):\n    return t_env.sql_query("SELECT order_id, amount FROM orders WHERE amount > 20")`;
  await editor(page).fill(code);
  await page.getByLabel("Write the results to").selectOption("+");
  await expect(page.getByRole("dialog").getByText(/^order_id/)).toBeVisible({ timeout: 60_000 });
  await page.getByRole("dialog").getByLabel("Table name").fill(LARGE);
  await button(page, "Create table").click();
  await expect(page.getByLabel("Write the results to")).toHaveValue(LARGE);
  await button(page, "Save job").click();
  await expect(page.getByRole("heading", { name: "Large orders" })).toBeVisible({ timeout: 60_000 });
  await deploy(page, 1);
  await resultsAre(page, LARGE, /\d/);
  await stopJob(page, "Large orders");
});
