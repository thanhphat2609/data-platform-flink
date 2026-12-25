import { expect, test } from "@playwright/test";
import { openWorksheet, rows, run, SHOP, stopJob } from "./helpers";

const headers = { "X-Requested-With": "tests" };
const MADE = { timeout: 60_000 }; // Flink checks the source, the table in the lake and the job

test("a table of a database is copied into the lake", async ({ page, request }) => {
  test.setTimeout(240_000);

  await test.step("an admin lets streaming jobs follow the database", async () => {
    await request.post("/api/v1/connections", { headers, data: SHOP });
    await page.goto("/connections");
    await page.getByRole("button", { name: "Shop", exact: true }).click();
    await page.getByLabel("In streaming jobs").selectOption({ label: "Follow every change of its rows" });
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByRole("cell", { name: /Follows changes/ })).toBeVisible();
  });

  await test.step("choose the table, and the platform makes the rest", async () => {
    await page.goto("/ingestion");
    await page.getByRole("link", { name: "New ingestion" }).click();
    await page.getByLabel("Connection").selectOption({ label: "Shop" });
    await page.getByLabel("Table in the database").selectOption("customers");
    await expect(page.getByLabel("Name of the new table")).toHaveValue("lake_customers");
    await page.getByRole("button", { name: "Create", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Copy lake_customers" })).toBeVisible(MADE);
  });

  await test.step("deploy it", async () => {
    await page.getByRole("button", { name: "Deploy", exact: true }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Deploy version 1" }).click();
    await expect(page.getByRole("status").locator(".badge")).toHaveText("Running", { timeout: 120_000 });
    await page.goto("/ingestion");
    const line = page.getByRole("row", { name: /lake_customers/ });
    await expect(line).toContainText("Running");
    await expect(line).toContainText("As before");
  });

  await test.step("everybody can query it, and see that it is in the lake", async () => {
    await openWorksheet(page, "Lake", "SELECT COUNT(*) FROM lake_customers");
    await run(page).click();
    await expect(rows(page)).toHaveText(/500/, { timeout: 30_000 });
    await page.goto("/tables");
    await expect(page.getByRole("row", { name: /^lake_customers / })).toContainText("Lake");
    await page.getByRole("link", { name: "lake_customers", exact: true }).click();
    await expect(page.getByText("In the lake. Key: customer_id.")).toBeVisible();
  });

  await page.goto("/jobs");
  await page.getByRole("link", { name: "Copy lake_customers" }).click();
  await stopJob(page);
});

test("a source that has changed says what happens to each column", async ({ page }) => {
  const changes = [
    { text: "price is gone", breaks: true, type: null },
    { text: "size is new", breaks: false, type: "INT" },
  ];
  const job = { id: "1", name: "Copy items", description: "", team: "Data", deployment: null, newest_version: null };
  const line = { job, source: "items", connection: "Shop", table: "lake_items", changes };
  await page.route("**/api/v1/ingestions", (route) => route.fulfill({ json: [line] }));
  await page.goto("/ingestion");
  await page.getByRole("button", { name: "Has changed" }).click();
  const dialog = page.getByRole("dialog", { name: "items has changed" });
  await expect(dialog).toContainText("It is left out. Its old values stay, new rows have none.");
  await expect(dialog).toContainText("It is added, as INT. Rows from before have no value.");
  await expect(dialog.getByRole("button", { name: "Make a new version" })).toBeVisible();
});
