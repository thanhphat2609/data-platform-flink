import { expect, test } from "@playwright/test";

const NAME = "orders_copy";

test("add a table from a topic, change it, delete it", async ({ page }) => {
  await page.goto("/tables");
  await page.getByRole("link", { name: "Add a table" }).click();
  await page.getByLabel("Kafka topic", { exact: true }).selectOption({ value: "orders" });
  await expect(page.getByLabel("Name of column 1", { exact: true })).toHaveValue("order_id");
  await expect(page.getByLabel("Table name")).toHaveValue("orders");
  await expect(page.getByLabel("Time column")).toHaveValue("order_time");
  await page.getByLabel("Table name").fill(NAME);

  // Flink checks the types before the table is saved.
  const type = page.getByLabel("Type of column 1", { exact: true });
  await type.fill("BIGINTT");
  await page.getByRole("button", { name: "Add table" }).click();
  await expect(page.getByRole("alert")).toContainText("BIGINTT");
  await type.fill("BIGINT");
  await page.getByRole("button", { name: "Add table" }).click();

  const row = page.getByRole("row", { name: new RegExp(NAME) });
  await expect(row).toBeVisible();
  await row.getByRole("link", { name: NAME }).click();
  await expect(page.getByLabel("Table name")).not.toBeEditable();
  await page.getByLabel("Description").fill("A second look at the orders");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(row).toContainText("A second look at the orders");

  await page.getByRole("button", { name: `Delete ${NAME}` }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: `Delete ${NAME}` })
    .click();
  await expect(row).toBeHidden();
});
