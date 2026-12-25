// The pictures in docs/images: make screenshots
import { expect, test } from "@playwright/test";
import { addOrders, openWorksheet, rows, run, stop } from "./helpers";

test.skip(!process.env.SCREENSHOTS, "only for make screenshots");
test.use({ viewport: { width: 1360, height: 800 }, deviceScaleFactor: 2 });

const SQL = `-- Orders and revenue of each city, live
SELECT
  city,
  COUNT(*) AS orders,
  SUM(amount) AS revenue,
  MAX(order_time) AS last_order
FROM orders
WHERE status <> 'cancelled'
GROUP BY city`;

for (const theme of ["light", "dark"] as const) {
  test(`pictures, ${theme}`, async ({ page, request }) => {
    const shot = (name: string) => page.screenshot({ path: `../../docs/images/${name}-${theme}.png` });
    await page.emulateMedia({ colorScheme: theme });
    await addOrders(request);
    await openWorksheet(page, "Orders per city", SQL);
    await page.getByRole("button", { name: "orders", exact: true }).click();
    await run(page).click();
    await expect(rows(page)).toHaveCount(4);
    await page.waitForTimeout(4000); // so that changes have come in, and the slot shows as used
    await shot("worksheet");
    await stop(page).click();
    await page.goto("/tables/new");
    await page.getByLabel("Kafka topic").selectOption({ value: "orders" });
    await expect(page.getByLabel("Time column")).toBeVisible();
    await shot("add-table");
  });
}
