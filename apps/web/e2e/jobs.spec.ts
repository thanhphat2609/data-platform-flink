import { expect, test, type Page } from "@playwright/test";
import { addOrders, editor, openWorksheet, rows, run, stop, write } from "./helpers";

const PER_CITY = "SELECT city, COUNT(*) AS orders\nFROM orders\nGROUP BY city";

const RESULTS = `orders_per_city_${Date.now()}`; // a new one each time, because Kafka keeps the topic

const button = (page: Page, name: string | RegExp) => page.getByRole("button", { name, exact: true });
const badge = (page: Page) => page.getByRole("status").locator(".badge");

/** Press Deploy, and take what the dialog proposes. */
async function deploy(page: Page, version: number) {
  await button(page, "Deploy").click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: `Deploy version ${version}` })
    .click();
}

// One story, in order: each step needs the one before it.
test("from a worksheet to a job that is changed, goes back by itself, and is stopped", async ({ page, request }) => {
  test.setTimeout(300_000);
  await addOrders(request);

  await test.step("save a query as a job, with a new table for its results", async () => {
    await openWorksheet(page, "Per city", PER_CITY);
    await button(page, "Save as job").click();
    await expect(editor(page)).toContainText("GROUP BY city");
    await page.getByLabel("Name", { exact: true }).fill("Orders per city");
    await page.getByLabel("Write the results to").selectOption("+");
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Table name").fill(RESULTS);
    await dialog.getByRole("radio", { name: /In Kafka/ }).check();
    await expect(button(page, "Create table")).toBeDisabled(); // rows change later, so it needs a key
    await dialog.getByRole("checkbox", { name: "city" }).check();
    await button(page, "Create table").click();
    await expect(page.getByLabel("Write the results to")).toHaveValue(RESULTS);
    await button(page, "Save job").click();
    await expect(page.getByRole("heading", { name: "Orders per city" })).toBeVisible();
  });

  await test.step("deploy it", async () => {
    await deploy(page, 1);
    await expect(badge(page)).toHaveText("Running", { timeout: 60_000 });
  });

  await test.step("a new version goes on from the saved state", async () => {
    await page.getByRole("link", { name: "Edit" }).click();
    await write(page, `${PER_CITY} -- the same`);
    await page.getByLabel("What changes").fill("A comment");
    await button(page, "Save version").click();
    await deploy(page, 2);
    await page.getByRole("tab", { name: "Deployments" }).click();
    await expect(page.getByRole("row").nth(1)).toContainText("where version 1 is stopped");
    await expect(badge(page)).toHaveText("Running", { timeout: 60_000 });
  });

  await test.step("a version whose state does not fit is taken back", async () => {
    await page.getByRole("link", { name: "Edit" }).click();
    await write(page, PER_CITY.replace("COUNT(*)", "COUNT(DISTINCT customer_id)"));
    await button(page, "Save version").click();
    await deploy(page, 3);
    await expect(page.getByText("Went back to version 2")).toBeVisible({ timeout: 90_000 });
    await expect(badge(page)).toHaveText("Running", { timeout: 60_000 });
    await page.getByRole("tab", { name: "Deployments" }).click();
    await expect(page.getByRole("row", { name: /Failed/ })).toContainText("does not fit the new SQL");
  });

  await test.step("its log is there", async () => {
    await page.getByRole("tab", { name: "Log" }).click();
    await expect(page.locator(".job-log")).toContainText("INFO");
  });

  await test.step("the results can be read like any table", async () => {
    const jobPage = page.url();
    await openWorksheet(page, "Results", `SELECT * FROM ${RESULTS}`);
    await run(page).click();
    await expect(rows(page)).toHaveCount(4);
    await stop(page).click();
    await page.goto(jobPage);
  });

  await test.step("its numbers are there after a minute", async () => {
    await page.getByRole("tab", { name: "Metrics" }).click();
    const chart = page.getByRole("img", { name: /^Rows per second/ });
    await expect(chart).toBeVisible({ timeout: 100_000 });
    await chart.focus();
    await page.keyboard.press("ArrowLeft");
    await expect(page.locator(".chart__tip")).toContainText("Written");
  });

  await test.step("stop it, then delete it", async () => {
    await button(page, "Stop").click();
    await expect(badge(page)).toHaveText("Stopped", { timeout: 60_000 });
    await button(page, "Delete").click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete Orders per city" }).click();
    await expect(page.getByRole("heading", { name: "Streaming jobs" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Orders per city" })).toBeHidden();
  });
});

test("a job whose columns do not fit the table is not saved", async ({ page, request }) => {
  await addOrders(request);
  await page.goto("/jobs/new");
  await page.getByLabel("Name", { exact: true }).fill("Wrong");
  await write(page, "SELECT 1 AS x");
  await page.getByLabel("Write the results to").selectOption("orders");
  await button(page, "Save job").click();
  await expect(page.getByRole("alert")).toContainText(/do not match/);
});
