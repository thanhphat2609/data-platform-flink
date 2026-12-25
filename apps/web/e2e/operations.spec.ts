import { expect, test, type Browser, type Page } from "@playwright/test";
import { addOrders, editor } from "./helpers";

const PASSWORD = "a-password-for-tests";

async function addPerson(page: Page, name: string, role: string, team: string) {
  await page.goto("/people");
  await page.getByRole("button", { name: "Add a person" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill(name);
  await dialog.getByLabel("Email").fill(`${name.toLowerCase()}@example.com`);
  await dialog.getByRole("combobox", { name: "Team" }).fill(team);
  await dialog.getByLabel("Password").fill(PASSWORD);
  await dialog.getByRole("radio", { name: role }).check();
  await dialog.getByRole("button", { name: "Add" }).click();
  await expect(page.getByRole("row", { name: new RegExp(`${name}.*${team}.*${role}`) })).toBeVisible();
}

/** A browser of its own, as somebody else. */
async function signIn(browser: Browser, name: string): Promise<Page> {
  const page = await (await browser.newContext({ storageState: undefined })).newPage();
  await page.goto("/");
  await page.getByLabel("Email").fill(`${name.toLowerCase()}@example.com`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
  return page;
}

test("an editor makes a job, and an admin looks at it first", async ({ page, browser, request }) => {
  await addOrders(request);
  await addPerson(page, "Mai", "Editor", "Food");
  const mai = await signIn(browser, "Mai");
  await expect(mai.getByRole("link", { name: "People" })).toBeHidden();

  const job = `Big orders ${Date.now()}`; // the audit log keeps the names of earlier tests
  await test.step("a table of the team, and a job that writes into it", async () => {
    const results = `big_orders_${Date.now()}`;
    await mai.goto("/jobs/new");
    await mai.getByLabel("Name", { exact: true }).fill(job);
    await editor(mai).fill("SELECT order_id, amount\nFROM orders\nWHERE amount > 50");
    const output = mai.getByLabel("Write the results to");
    await expect(output.getByRole("option", { name: "orders", exact: true })).toHaveCount(0); // of another team
    await output.selectOption("+");
    await mai.getByRole("dialog").getByLabel("Table name").fill(results);
    await mai.getByRole("button", { name: "Create table" }).click();
    await expect(output).toHaveValue(results);
    await mai.getByRole("button", { name: "Save job" }).click();
    await expect(mai.getByRole("status")).toContainText("Version 1 waits for a review by an admin");
    await expect(mai.getByRole("button", { name: "Deploy", exact: true })).toBeDisabled();
  });

  await test.step("the admin sends it back, then approves the next version", async () => {
    await page.goto("/reviews");
    const card = (version: number) => page.getByRole("article", { name: `${job}, version ${version}` });
    await expect(card(1).locator(".diff")).toContainText("+ WHERE amount > 50");
    await card(1).getByLabel("Comment").fill("Use 100");
    await card(1).getByRole("button", { name: "Send back" }).click();
    await expect(page.getByText("Nothing waits for you")).toBeVisible();
    await expect(mai.getByRole("status")).toContainText("Use 100");

    await mai.getByRole("link", { name: "Edit" }).click();
    await editor(mai).fill("SELECT order_id, amount\nFROM orders\nWHERE amount > 100");
    await mai.getByRole("button", { name: "Save version" }).click();
    await expect(mai.getByRole("status")).toContainText("Version 2 waits");
    await page.reload();
    await card(2).getByRole("button", { name: "Approve" }).click();
    await expect(mai.getByRole("button", { name: "Deploy", exact: true })).toBeEnabled();
  });

  await test.step("the audit log has all of it", async () => {
    await page.goto("/audit");
    await page.getByLabel("Search").fill(job);
    await expect(page.getByRole("row", { name: `approved job ${job} version 2` })).toBeVisible();
    await expect(page.getByRole("row", { name: `mai@example.com saved job ${job}` })).toHaveCount(2);
    await expect(page.getByRole("row", { name: `sent back job ${job} version 1: Use 100` })).toBeVisible();
  });
  await mai.context().close();
});

test("a viewer looks at everything and changes nothing", async ({ page, browser, request }) => {
  await addOrders(request);
  await addPerson(page, "Linh", "Viewer", "Food");
  const linh = await signIn(browser, "Linh");
  await linh.goto("/tables");
  await expect(linh.getByRole("link", { name: "Add a table" })).toBeHidden();
  await expect(linh.getByRole("button", { name: "Delete orders" })).toBeHidden();
  await linh.getByRole("link", { name: "orders", exact: true }).click();
  await expect(linh.getByText("belongs to the team Data Team")).toBeVisible();
  await expect(linh.getByLabel("Table name")).toBeDisabled();
  await linh.goto("/worksheets");
  await linh.getByRole("button", { name: "New worksheet" }).click();
  await expect(linh.getByRole("button", { name: "Run", exact: true })).toBeVisible();
  await expect(linh.getByRole("button", { name: "Save as job" })).toBeHidden();

  await linh.getByRole("button", { name: "Change password" }).click();
  const dialog = linh.getByRole("dialog");
  await dialog.getByLabel("Password now").fill(PASSWORD);
  await dialog.getByLabel("New password").fill("short");
  await dialog.getByRole("button", { name: "Change password" }).click();
  await expect(dialog.getByRole("alert")).toContainText("at least 12");
  await dialog.getByLabel("New password").fill(`${PASSWORD}-2`);
  await dialog.getByRole("button", { name: "Change password" }).click();
  await expect(dialog).toBeHidden();
  await linh.context().close();
});

test("operations shows both clusters", async ({ page }) => {
  await page.goto("/operations");
  for (const name of ["Live cluster", "Jobs cluster"])
    await expect(page.getByRole("region", { name })).toContainText(/\d+ of \d+ slots used, on \d worker/);
  await expect(page.getByText("No job has a problem.")).toBeVisible();
});

test("a channel that does not answer is not saved", async ({ page }) => {
  await page.goto("/alert-channels");
  await page.getByRole("button", { name: "Add a channel" }).click();
  await page.getByLabel("Name").fill("#nobody");
  await page.getByLabel("Webhook address").fill("http://127.0.0.1:1/hook");
  await page.getByRole("button", { name: "Try and save" }).click();
  await expect(page.getByRole("alert")).toContainText("#nobody does not answer", { timeout: 15_000 });
  expect(await (await page.request.get("/api/v1/alert-channels")).json()).toEqual([]);
});
