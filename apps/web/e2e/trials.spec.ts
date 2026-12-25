import { expect, test } from "@playwright/test";
import { addOrders, poster, stopJob } from "./helpers";

const PER_CITY = "SELECT city, COUNT(*) AS orders FROM orders GROUP BY city";
const RESULTS = `tested_${Date.now()}`; // a new one each time, because Kafka keeps the topic

test("a version is tested beside the one that runs", async ({ page, request }) => {
  test.setTimeout(300_000);
  await addOrders(request);
  const post = poster(request);
  await post("/tables", {
    name: RESULTS,
    topic: RESULTS,
    create_topic: true,
    columns: [
      { name: "city", type: "STRING" },
      { name: "orders", type: "BIGINT" },
    ],
    key_columns: ["city"],
  });
  const version = (sql: string) => ({ sql, output: RESULTS });
  const job = await post("/jobs", { name: "Tested job", ...version(PER_CITY) });
  await post(`/jobs/${job.id}/deploy`, { version: 1, start: "earliest" });
  await post(`/jobs/${job.id}/versions`, version(`${PER_CITY} -- the same`));
  await post(`/jobs/${job.id}/versions`, version(PER_CITY.replace("COUNT(*)", "COUNT(DISTINCT customer_id)")));
  await page.goto(`/jobs/${job.id}`);
  await expect(page.getByRole("status").locator(".badge")).toHaveText("Running", { timeout: 60_000 });

  const start = async (number: number) => {
    await page.getByRole("tab", { name: "Versions" }).click();
    await page.getByRole("button", { name: new RegExp(`^Version ${number}`) }).click();
    await page.getByRole("button", { name: `Test version ${number}` }).click();
    await page.getByRole("button", { name: "Start the test" }).click();
    const newest = page.locator("details").first();
    await expect(newest).toContainText(`Version ${number}`);
    await expect(newest.locator(".badge")).toHaveText("Finished", { timeout: 120_000 });
    return newest;
  };

  await test.step("a version that changes nothing gives the same results", async () => {
    await expect(await start(2)).toContainText(
      /The same results as version 1, 4 rows. It goes on from the saved state/,
    );
  });

  await test.step("another count is shown, and that its state does not fit", async () => {
    const found = await start(3);
    await expect(found).toContainText("4 changed. It does not go on from the saved state");
    await expect(found.getByRole("row", { name: /^Changed/ })).toHaveCount(4);
    await expect(found.locator("ins")).toHaveCount(4);
  });

  await test.step("the job has not noticed, and the dialog to deploy knows the result", async () => {
    await expect(page.getByRole("status").locator(".badge")).toHaveText("Running");
    await page.getByRole("button", { name: "Deploy", exact: true }).click();
    await expect(page.getByRole("dialog")).toContainText("Its last test: 4 rows. Compared with version 1: 4 changed");
    await page.keyboard.press("Escape");
  });

  await stopJob(page);
});

test("a job that is too small gets advice", async ({ page, request }) => {
  const jobs = await (await request.get("/api/v1/jobs")).json();
  const { id: job_id, name, team } = jobs.find((job: { name: string }) => job.name === "Tested job");
  const text = "It is behind and always busy";
  const advice = [{ job_id, name, team, parallelism: 2, kind: "more", text, better: 4 }];
  await page.route("**/api/v1/advice", (route) => route.fulfill({ json: advice }));
  await page.goto("/operations");
  await expect(page.getByRole("row", { name: /^Too small Tested job/ })).toContainText("2, better 4");
  await page.getByRole("link", { name: "Tested job" }).click();
  await page.getByRole("tab", { name: "Metrics" }).click();
  await page.getByRole("link", { name: "New version with 4" }).click();
  await expect(page.getByLabel("Parallelism")).toHaveValue("4");
});
