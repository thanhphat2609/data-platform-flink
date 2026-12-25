import { expect, test } from "@playwright/test";

const headers = { "X-Requested-With": "tests" };

test("the files of a table are looked after, with a real job", async ({ page, request }) => {
  test.setTimeout(120_000);
  const table = { name: "facts", lake: true, description: "A test", columns: [{ name: "id", type: "BIGINT" }] };
  await request.post("/api/v1/tables", { headers, data: table });
  await page.goto("/lake");
  await expect(page.getByRole("row", { name: /^facts / })).toBeVisible();
  await page.getByRole("button", { name: "facts", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Files of facts" });
  for (const work of ["Merge files", "Remove old versions", "Delete lost files"]) {
    await dialog.getByRole("button", { name: `${work} now` }).click();
    const line = dialog.getByRole("row", { name: new RegExp(work) }).first();
    await expect(line).toContainText("Succeeded", { timeout: 60_000 });
    // The platform may have cleaned the table itself, right after old versions went.
    await expect(line).toContainText(/admin@example.com|The platform/);
  }
  await page.keyboard.press("Escape");
  await expect(page.getByRole("row", { name: /^facts / })).toContainText("Lost files deleted");
});

test("the page tells what was won", async ({ page }) => {
  const size = { files: 4, bytes: 4_000_000, rows: 900, delete_files: 0, deletes: 0, versions: 12 };
  const before = { ...size, files: 50, delete_files: 10, deletes: 100 };
  const at = new Date().toISOString();
  const times = { created_at: at, started_at: at, ended_at: at };
  const merge = { ...times, id: "1", action: "merge", status: "succeeded", asked_by: null, before, after: size };
  const lost = { ...merge, id: "2", action: "clean", status: "failed", deleted_files: 0, note: "The job was lost" };
  const table = { id: "t", name: "sales", description: "", team: "Data", size, measured_at: at, last_run: lost };
  await page.route("**/api/v1/lake", (route) => route.fulfill({ json: [table] }));
  await page.route("**/api/v1/lake/t/runs", (route) =>
    route.fulfill({ json: [lost, { ...merge, deleted_files: 0, note: "" }] }),
  );
  await page.goto("/lake");
  const row = page.getByRole("row", { name: /^sales / });
  await expect(row).toContainText("4 MB");
  await expect(row).toContainText("1 MB");
  await expect(row).toContainText("Failed");
  await page.getByRole("button", { name: "sales" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("row", { name: /Merge files/ })).toContainText("60 files → 4");
  await expect(dialog.getByRole("row", { name: /Delete lost files/ })).toContainText("The job was lost");
});
