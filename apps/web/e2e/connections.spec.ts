import { expect, test } from "@playwright/test";
import { openWorksheet, rows, run, SHOP } from "./helpers";

const NAME = "Shop replica";
const TABLE = "replica_customers";

test("connect a database, add its table, and query it without Kafka", async ({ page }) => {
  await page.goto("/connections");
  await page.getByRole("button", { name: "Add a connection" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name", { exact: true }).fill(NAME);
  await dialog.getByLabel("Server").fill(SHOP.host);
  await dialog.getByLabel("Database").fill(SHOP.database);
  await dialog.getByLabel("User").fill(SHOP.username);
  await dialog.getByLabel("Certificate").selectOption(SHOP.tls);

  // It is tried before it is saved.
  await dialog.getByLabel("Password").fill("wrong");
  await dialog.getByRole("button", { name: "Try and save" }).click();
  await expect(dialog.getByRole("alert")).toContainText("Access denied");
  await dialog.getByLabel("Password").fill(SHOP.password);
  await dialog.getByRole("button", { name: "Try and save" }).click();
  await expect(page.getByRole("button", { name: NAME, exact: true })).toBeVisible();

  await page.goto("/tables/new");
  await page.getByLabel("In a database").check();
  await page.getByLabel("Connection").selectOption({ label: NAME });
  await page.getByLabel("Table in the database").selectOption("customers");
  await expect(page.getByLabel("Name of column 1", { exact: true })).toHaveValue("customer_id");
  await expect(page.getByRole("checkbox", { name: "customer_id" })).toBeChecked();
  await page.getByLabel("Table name").fill(TABLE);
  await page.getByRole("button", { name: "Add table" }).click();
  await expect(page.getByRole("row", { name: new RegExp(TABLE) })).toContainText(NAME);

  await openWorksheet(page, "Customers", `SELECT tier, COUNT(*) AS customers FROM ${TABLE} GROUP BY tier`);
  await run(page).click();
  await expect(rows(page)).toHaveCount(3);

  await page.goto("/connections");
  await page.getByRole("button", { name: `Delete ${NAME}` }).click();
  await dialog.getByRole("button", { name: `Delete ${NAME}` }).click();
  await expect(dialog.getByRole("alert")).toContainText(TABLE);
});
