import { expect, test } from "@playwright/test";
import { addOrders, openWorksheet } from "./helpers";

const PAGES = [
  "/tables",
  "/tables/new",
  "/history",
  "/jobs/new",
  "/batch/new",
  "/functions",
  "/functions/new",
  "/connections",
  "/operations",
  "/lake",
  "/reviews",
  "/audit",
  "/people",
];

test("nothing is wider than a phone", async ({ page, request }) => {
  await addOrders(request);
  await page.setViewportSize({ width: 375, height: 800 });
  const check = async () => {
    await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => document.documentElement.scrollWidth), page.url()).toBeLessThanOrEqual(375);
  };
  await openWorksheet(page, "Phone", "SELECT 1");
  await check();
  for (const path of PAGES) {
    await page.goto(path);
    await check();
  }
});

test("dialogs close with Escape and give the focus back", async ({ page, request }) => {
  await addOrders(request);
  await page.goto("/tables");
  const button = page.getByRole("button", { name: "Delete orders", exact: true });
  await button.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(button).toBeFocused();
});
