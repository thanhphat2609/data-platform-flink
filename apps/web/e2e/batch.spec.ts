import { expect, test, type Page } from "@playwright/test";
import { addOrders, addShop, editor, openWorksheet, rows, run } from "./helpers";

const PER_TIER = `SELECT {{ day }}, c.tier, COUNT(*), SUM(o.amount)
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_time >= {{ start }} AND o.order_time < {{ end }}
GROUP BY c.tier`;
const TOTAL = "SELECT `day`, 'all', SUM(orders), SUM(revenue) FROM tier_daily WHERE tier <> 'all' GROUP BY `day`";
const BROKEN = "SELECT `day`, 'all', 1 / (orders - orders), revenue FROM tier_daily";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const status = (page: Page) => page.getByRole("status").locator(".badge");

/** Run it for the last period, and open that run. */
async function runNow(page: Page) {
  await button(page, "Run now").click();
  await button(page, "Start").click();
  await expect(page.getByRole("heading", { name: /^Run of/ })).toBeVisible();
}

test("a job with two tasks fails, is repaired, and another job runs after it", async ({ page, request }) => {
  test.setTimeout(240_000);
  await addOrders(request);
  await addShop(request);

  await test.step("two tasks, every minute, from Kafka and MySQL into MySQL", async () => {
    await page.goto("/batch/new");
    await page.getByLabel("Name", { exact: true }).fill("Orders per tier");
    await page.getByLabel("Every").selectOption("cron");
    await page.getByLabel("Cron").fill("* * * * *");
    await expect(page.getByRole("status")).toContainText("Next:");
    await page.getByText("When a task fails").click();
    await page.getByLabel("Try again (times)").fill("0");
    await page.getByLabel("Task name").fill("per_tier");
    await page.getByLabel("Write the results to").selectOption("tier_daily");
    await editor(page).fill(PER_TIER);
    await button(page, "Add a task").click();
    await page.getByLabel("Task name").fill("total");
    await expect(page.getByRole("checkbox", { name: "per_tier" })).toBeChecked();
    await page.getByLabel("Write the results to").selectOption("tier_daily");
    await editor(page).fill(BROKEN);
    await button(page, "Save").click();
    await expect(page.getByRole("heading", { name: "Orders per tier" })).toBeVisible();
    await button(page, "Pause").click(); // so that only this test starts it
    await expect(button(page, "Resume")).toBeVisible();
  });

  await test.step("the second task fails, and says why", async () => {
    await page.waitForTimeout(1000);
    await runNow(page);
    await expect(status(page)).toHaveText("Failed", { timeout: 90_000 });
    const tasks = page.getByRole("group", { name: "Tasks" });
    await expect(tasks.getByRole("button", { name: /per_tier/ })).toContainText("Succeeded");
    await expect(tasks.getByRole("button", { name: /total/ })).toContainText("Failed");
    await expect(page.locator(".task-note")).toContainText("zero");
  });

  await test.step("another job follows it", async () => {
    await page.goto("/batch/new");
    await page.getByLabel("Name", { exact: true }).fill("After it");
    await page.getByLabel("Starts").selectOption("after");
    await page.getByLabel("Job before it").selectOption({ label: "Orders per tier" });
    await page.getByLabel("Write the results to").selectOption("tier_daily");
    await editor(page).fill("SELECT * FROM tier_daily");
    await button(page, "Save").click();
    await expect(page.getByText("After Orders per tier")).toBeVisible();
  });

  await test.step("with the repaired task both jobs succeed", async () => {
    await page.goto("/batch");
    await page.getByRole("link", { name: "Orders per tier" }).click();
    await page.getByRole("link", { name: "Edit" }).click();
    await page.getByRole("group", { name: "Tasks" }).getByRole("button", { name: /total/ }).click();
    await editor(page).fill(TOTAL);
    await button(page, "Save").click();
    await expect(page.getByText("2 by")).toBeVisible();
    await runNow(page);
    await expect(status(page)).toHaveText("Succeeded", { timeout: 90_000 });
    await page.goto("/batch");
    await expect(page.getByRole("row", { name: /After it/ })).toContainText("Succeeded", { timeout: 60_000 });
  });

  await test.step("the results are in the database", async () => {
    await openWorksheet(page, "Totals", "SELECT tier, orders FROM tier_daily WHERE tier = 'all'");
    await run(page).click();
    await expect(rows(page)).toHaveCount(1);
  });
});
