// What the demo writes and presses again and again.
import { expect, type Page } from "@playwright/test";
import type { Camera } from "./camera";
import { rows, run } from "./helpers";

export const ADMIN = { email: "admin@example.com", password: process.env.ADMIN_PASSWORD ?? "local-only-password" };
export const MAI = { email: "mai@example.com", password: "mai-from-the-demo" };

export const PER_CITY = `SELECT city, COUNT(*) AS orders, SUM(amount) AS revenue
FROM orders
GROUP BY city`;
export const NOT_CANCELLED = PER_CITY.replace("\nGROUP", "\nWHERE status <> 'cancelled'\nGROUP");
export const PER_TIER_LIVE = `SELECT c.tier, COUNT(*) AS orders
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
GROUP BY c.tier`;
export const PER_TIER = `SELECT {{ day }}, c.tier, COUNT(*), SUM(o.amount)
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_time >= {{ start }} AND o.order_time < {{ end }}
GROUP BY c.tier`;
export const TOTAL = `SELECT \`day\`, 'all', SUM(orders), SUM(revenue)
FROM tier_daily
WHERE tier <> 'all'
GROUP BY \`day\``;
export const SIZE_OF = `from pyflink.table.udf import udf


@udf(result_type="STRING")
def size_of(amount):
    return "large" if amount > 20 else "small"`;

export const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
export const menu = (page: Page, name: string) =>
  page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true });
export const badge = (page: Page) => page.getByRole("status").locator(".badge");

export async function signIn(page: Page, who: typeof ADMIN) {
  await page.getByLabel("Email").fill(who.email);
  await page.getByLabel("Password").fill(who.password);
  await button(page, "Sign in").click();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
}

export async function newWorksheet(page: Page, name: string) {
  await menu(page, "Worksheets").click();
  const before = page.url();
  await button(page, "New worksheet").first().click();
  await expect(page).not.toHaveURL(before);
  await expect(page.getByRole("button", { name: /^Rename/ })).toBeVisible();
  await page.getByRole("button", { name: /^Rename/ }).click();
  await page.getByLabel("Name of the worksheet").fill(name);
  await page.keyboard.press("Enter");
}

/** The dialog "New table for the results". */
export async function newOutput(page: Page, name: string, where: RegExp, key?: string) {
  await page.getByLabel("Write the results to").selectOption("+");
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Table name").fill(name);
  await dialog.getByRole("radio", { name: where }).check();
  if (key) await dialog.getByRole("checkbox", { name: key }).check();
}

export async function create(page: Page, name: string) {
  await button(page, "Create table").click();
  await expect(page.getByLabel("Write the results to")).toHaveValue(name);
}

export async function deploy(page: Page, version: number) {
  await button(page, "Deploy").click();
  await page.waitForTimeout(1200);
  await page
    .getByRole("dialog")
    .getByRole("button", { name: `Deploy version ${version}` })
    .click();
}

export const runs = (page: Page) => expect(badge(page)).toHaveText("Running", { timeout: 90_000 });

export async function openJob(page: Page, name: string) {
  await menu(page, "Streaming jobs").click();
  await page.getByRole("link", { name, exact: true }).click();
}

/** Start a batch job by hand, and stay on the page of the run. */
export async function runNow(page: Page, film: Camera) {
  await button(page, "Run now").click();
  await button(page, "Start").click();
  await film.wait(() => expect(badge(page)).toHaveText("Succeeded", { timeout: 120_000 }));
}

/** Add a table of the connection "Shop". */
export async function addFromShop(page: Page, name: string) {
  await menu(page, "Tables").click();
  await page.getByRole("link", { name: "Add a table" }).first().click();
  await page.getByLabel("In a database").check();
  await page.getByLabel("Connection").selectOption({ label: "Shop" });
  await page.getByLabel("Table in the database").selectOption(name);
  await expect(page.getByLabel("Name of column 1", { exact: true })).toHaveValue(/customer_id|day/);
  await button(page, "Add table").click();
  await expect(page.getByRole("link", { name, exact: true })).toBeVisible();
}

export async function newJob(page: Page, kind: "Streaming jobs" | "Batch jobs", name: string) {
  await menu(page, kind).click();
  await page
    .getByRole("link", { name: /^New (batch )?job$/ })
    .first()
    .click();
  await page.getByLabel("Name", { exact: true }).fill(name);
}

export async function fillInMai(page: Page) {
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill("Mai");
  await dialog.getByLabel("Email").fill(MAI.email);
  await dialog.getByRole("combobox", { name: "Team" }).fill("Data Team");
  await dialog.getByLabel("Password").fill(MAI.password);
  await dialog.getByRole("radio", { name: "Editor" }).check();
}

/** Ask in a new worksheet, and wait for so many rows. */
export async function ask(page: Page, film: Camera, name: string, sql: string, count: number) {
  await newWorksheet(page, name);
  await film.type(sql);
  await run(page).click();
  await film.wait(() => expect(rows(page)).toHaveCount(count, { timeout: 60_000 }));
}
