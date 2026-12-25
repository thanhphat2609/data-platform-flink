import { expect, test } from "@playwright/test";
import { addShop, openWorksheet, rows, run, write } from "./helpers";

test("a batch job copies a table into the lake, and replaces the whole copy each time", async ({ page, request }) => {
  test.setTimeout(240_000);
  await addShop(request);

  await test.step("write one SELECT, and make the table for it", async () => {
    await page.goto("/batch/new");
    await page.getByLabel("Name", { exact: true }).fill("Copy customers");
    await write(page, "SELECT * FROM customers");
    await page.getByLabel("Write the results to").selectOption("+");
    const dialog = page.getByRole("dialog", { name: "New table for the results" });
    await dialog.getByLabel("Table name").fill("lake_customers");
    await dialog.getByRole("button", { name: "Create table" }).click();
    await expect(page.getByLabel("Write the results to")).toHaveValue("lake_customers", { timeout: 30_000 });
    await page.getByLabel("Rows that are there already").selectOption({ label: "Replace the whole table" });
    await page.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Copy customers" })).toBeVisible({ timeout: 30_000 });
  });

  for (const time of ["first", "second"]) {
    await test.step(`the ${time} run`, async () => {
      await page.getByRole("button", { name: "Run now", exact: true }).click();
      await page.getByRole("button", { name: "Start", exact: true }).click();
      await expect(page.getByRole("status").locator(".badge")).toHaveText("Succeeded", { timeout: 90_000 });
      await expect(page.getByText("Replaces all rows of lake_customers")).toBeVisible();
      await page.goBack();
    });
  }

  await test.step("every customer is there once, although the table has no key", async () => {
    await openWorksheet(page, "Lake", "SELECT COUNT(*) FROM lake_customers");
    await run(page).click();
    await expect(rows(page)).toHaveText(/500/, { timeout: 30_000 });
  });

  await test.step("a table outside the lake has no such choice", async () => {
    await page.goto("/batch/new");
    await page.getByLabel("Write the results to").selectOption("tier_daily");
    await expect(page.getByLabel("Rows that are there already")).toBeHidden();
  });
});
