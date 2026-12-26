// The steps of docs/guides/demo.md, on an empty platform: make demo
import { expect, test } from "@playwright/test";
import { Camera, WINDOW } from "./camera";
import {
  ADMIN,
  MAI,
  ask,
  addFromShop,
  fillInMai,
  newJob,
  PER_CITY,
  NOT_CANCELLED,
  PER_TIER_LIVE,
  PER_TIER,
  TOTAL,
  SIZE_OF,
  button,
  menu,
  signIn,
  newWorksheet,
  newOutput,
  create,
  deploy,
  runs,
  openJob,
  runNow,
} from "./demo.parts";
import { rows, run, SHOP, stop, write } from "./helpers";

test.skip(!process.env.DEMO, "only for make demo");
test.use({ viewport: null, launchOptions: { args: WINDOW }, storageState: { cookies: [], origins: [] } });

test("the demo", async ({ page }) => {
  test.setTimeout(1_200_000);
  const film = new Camera(page);
  await page.goto("/");
  await expect(page.getByLabel("Email")).toBeVisible();
  await film.start();

  await test.step("sign in", async () => {
    await film.chapter("Data Platform Flink", "From live SQL to streaming and batch jobs, step by step");
    await film.say("Sign in. Your admin makes an account for you.");
    await signIn(page, ADMIN);
    await film.say("The menu follows your work: explore, build, operate, set up.");
  });

  await test.step("add a table", async () => {
    await film.chapter("1. Add a table", "A table gives names and types to the messages of a Kafka topic");
    await menu(page, "Tables").click();
    await page.getByRole("link", { name: "Add a table" }).first().click();
    await page.getByLabel("Kafka topic", { exact: true }).selectOption({ value: "orders" });
    await expect(page.getByLabel("Name of column 1", { exact: true })).toHaveValue("order_id");
    await film.say("Choose the topic. The platform reads some messages and fills in the columns.");
    await page.getByLabel("Type of column 5", { exact: true }).fill("DECIMAL(10, 2)");
    await film.say("Money needs exact numbers: DECIMAL instead of DOUBLE.");
    await film.picture("add-table");
    await button(page, "Add table").click();
    await expect(page.getByRole("link", { name: "orders", exact: true })).toBeVisible();
    await film.say("Flink has checked the table. Now everybody can use it.");
  });

  await test.step("live SQL", async () => {
    await film.chapter("2. Ask with live SQL", "A worksheet shows the answer, and it changes while orders come in");
    await newWorksheet(page, "Orders per city");
    await film.type(PER_CITY.replace("city,", "citi,"));
    await expect(page.locator(".cm-lintRange-error").first()).toBeVisible();
    await film.say("A mistake is underlined while you write. The column is “city”, not “citi”.");
    await film.type(PER_CITY);
    await run(page).click();
    await film.wait(() => expect(rows(page)).toHaveCount(4));
    await film.say("Four cities. The numbers go up with every new order.");
    await film.picture("live-sql");
    await stop(page).click();
    await expect(page.getByText("Stopped by you")).toBeVisible();
    await film.say("Stop it when you have seen enough. A live query only shows rows. It saves nothing.");
  });

  await test.step("a database", async () => {
    await film.chapter("3. Connect a database", "Flink reads MySQL directly. Nothing has to go through Kafka first");
    await menu(page, "Connections").click();
    await button(page, "Add a connection").first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Name", { exact: true }).fill("Shop");
    await dialog.getByLabel("Server").fill("mysql");
    await dialog.getByLabel("Database").fill(SHOP.database);
    await dialog.getByLabel("User").fill(SHOP.username);
    await dialog.getByLabel("Password").fill(SHOP.password);
    await dialog.getByLabel("Certificate").selectOption(SHOP.tls);
    await film.say("The platform tries the connection first, and stores the password locked.");
    await film.picture("connection");
    await dialog.getByRole("button", { name: "Try and save" }).click();
    await expect(button(page, "Shop")).toBeVisible();
    for (const name of ["customers", "tier_daily"]) await addFromShop(page, name);
    await film.say("“customers” is a source. “tier_daily” is empty, and a batch job will fill it later.");
    await ask(page, film, "Orders per tier", PER_TIER_LIVE, 3);
    await film.say("One query joins Kafka and MySQL, live.");
    await film.picture("join");
    await stop(page).click();
  });

  await test.step("a streaming job", async () => {
    await film.chapter("4. Make a streaming job", "A job runs all the time, also when your browser is closed");
    await menu(page, "Worksheets").click();
    await page.getByRole("link", { name: "Orders per city", exact: true }).click();
    await button(page, "Save as job").click();
    await page.getByLabel("Name", { exact: true }).fill("Orders per city");
    await newOutput(page, "orders_per_city", /In Kafka/, "city");
    await film.say("You choose where the results go: into the lake, or into Kafka. The key says which row changes.");
    await film.picture("new-output");
    await create(page, "orders_per_city");
    await button(page, "Save job").click();
    await expect(page.getByRole("heading", { name: "Orders per city" })).toBeVisible();
    await film.say("It is saved, but nothing runs yet. Deploy starts it.");
    await deploy(page, 1);
    await film.wait(() => runs(page));
    await film.say("The job runs now, and Flink saves its state regularly.");
    await film.picture("job");
  });

  await test.step("change it", async () => {
    await film.chapter("5. Change it safely", "Test a new version beside the one that runs");
    await page.getByRole("link", { name: "Edit" }).click();
    await film.type(NOT_CANCELLED);
    await page.getByLabel("What changes").fill("Leave out cancelled orders");
    await film.say("An edit never changes a version. It makes a new one.");
    await button(page, "Save version").click();
    await page.getByRole("tab", { name: "Versions" }).click();
    await page.getByRole("button", { name: /^Version 2/ }).click();
    await button(page, "Test version 2").click();
    await button(page, "Start the test").click();
    await film.say("Both versions read the same messages. The running job and its table are not touched.");
    await film.wait(() => expect(page.locator("details .badge").first()).toHaveText("Finished", { timeout: 120_000 }));
    await film.say("You see what would change before you deploy: four rows, with smaller numbers.");
    await film.picture("test");
    await deploy(page, 2);
    await page.getByRole("tab", { name: "Deployments" }).click();
    await expect(page.getByRole("row").nth(1)).toContainText("where version 1 is stopped");
    await film.wait(() => runs(page));
    await film.say("Version 2 goes on from the saved state of version 1.");
  });

  await test.step("a bad version", async () => {
    await film.chapter("6. A bad version goes back", "What happens when a change does not fit?");
    await page.getByRole("link", { name: "Edit" }).click();
    await film.type(NOT_CANCELLED.replace("COUNT(*)", "COUNT(DISTINCT customer_id)"));
    await button(page, "Save version").click();
    await film.say("It counts something else now, so the saved state cannot fit.");
    await deploy(page, 3);
    await film.wait(() => expect(page.getByText("Went back to version 2")).toBeVisible({ timeout: 120_000 }));
    await film.wait(() => runs(page));
    await page.getByRole("tab", { name: "Deployments" }).click();
    await film.say("The platform saw the failure, and version 2 runs again by itself.");
    await film.picture("went-back");
  });

  await test.step("the lake", async () => {
    await film.chapter("7. Keep every order in the lake", "Kafka deletes old messages. Tables of the lake stay");
    await newJob(page, "Streaming jobs", "Keep all orders");
    await film.type("SELECT * FROM orders");
    await newOutput(page, "lake_orders", /In the lake/);
    await film.say("A copy is only a SELECT. The platform makes the Iceberg table from its columns.");
    await create(page, "lake_orders");
    await button(page, "Save job").click();
    await expect(page.getByRole("heading", { name: "Keep all orders" })).toBeVisible();
    await deploy(page, 1);
    await film.wait(() => runs(page));
    await ask(page, film, "Orders in the lake", "SELECT COUNT(*) AS orders FROM lake_orders", 1);
    await film.say("Every order is in the lake now, and new ones follow all the time.");
  });

  await test.step("a batch copy", async () => {
    await film.chapter("8. Copy a table by schedule", "A batch job does its work, and is over");
    await newJob(page, "Batch jobs", "Copy customers");
    await film.type("SELECT * FROM customers");
    await newOutput(page, "lake_customers", /In the lake/);
    await create(page, "lake_customers");
    await page.getByLabel("Rows that are there already").selectOption({ label: "Replace the whole table" });
    await film.say("“Replace the whole table”: customers that were deleted in MySQL go from the copy, too.");
    await film.picture("batch-copy");
    await button(page, "Save").click();
    await expect(page.getByRole("heading", { name: "Copy customers" })).toBeVisible();
    await film.say("It runs every day by itself. We do not wait: Run now.");
    await runNow(page, film);
    await ask(page, film, "Copy of customers", "SELECT COUNT(*) AS customers FROM lake_customers", 1);
    await film.say("All 500 customers are in the lake.");
  });

  await test.step("tasks", async () => {
    await film.chapter("9. A batch job with two tasks", "The second task starts when the first one has succeeded");
    await newJob(page, "Batch jobs", "Sales per tier");
    await page.getByLabel("Every").selectOption("cron");
    await page.getByLabel("Cron").fill("*/5 * * * *");
    await film.say("Every five minutes, so that we see something today. A real one would run each night.");
    await page.getByLabel("Task name").fill("per_tier");
    await page.getByLabel("Write the results to").selectOption("tier_daily");
    await film.type(PER_TIER);
    await film.say("{{ start }} and {{ end }} are the period of the run, here the last five minutes.");
    await button(page, "Add a task").click();
    await page.getByLabel("Task name").fill("total");
    await expect(page.getByRole("checkbox", { name: "per_tier" })).toBeChecked();
    await page.getByLabel("Write the results to").selectOption("tier_daily");
    await film.type(TOTAL);
    await film.say("The task “total” waits for “per_tier”, and adds one row for all tiers.");
    await film.picture("batch-tasks");
    await button(page, "Save").click();
    await expect(page.getByRole("heading", { name: "Sales per tier" })).toBeVisible();
    await button(page, "Pause").click(); // so that only this test starts it
    await runNow(page, film);
    await film.say("Each run shows its tasks, how long they took, and the log.");
    await film.picture("batch-run");
    await ask(page, film, "Results", "SELECT * FROM tier_daily", 4);
    await film.say("The results are in MySQL: three tiers, and the total.");
    await film.picture("batch-result");
  });

  await test.step("Python", async () => {
    await film.chapter("10. Python, where SQL is not enough", "Write a function once, and call it in every job");
    await menu(page, "Functions").click();
    await page.getByRole("link", { name: "New function" }).first().click();
    await write(page, SIZE_OF);
    await page.getByLabel("Values").fill("30\n5");
    await button(page, "Run").click();
    await expect(page.getByRole("row", { name: "size_of(30)" })).toContainText('"large"');
    await film.say("Try it with some values before you save it.");
    await film.picture("function");
    await button(page, "Save function").click();
    await expect(page.getByRole("link", { name: "size_of" })).toBeVisible();
    await newJob(page, "Streaming jobs", "Order sizes");
    await film.type("SELECT order_id, amount, size_of(amount) AS size\nFROM orders");
    await film.wait(() => newOutput(page, "lake_sizes", /In the lake/));
    await create(page, "lake_sizes");
    await button(page, "Save job").click();
    await film.wait(() => expect(page.getByRole("heading", { name: "Order sizes" })).toBeVisible({ timeout: 60_000 }));
    await deploy(page, 1);
    await film.wait(() => runs(page));
    await film.say("Jobs with Python run on a cluster of their own, so they cannot slow down the SQL jobs.");
  });

  await test.step("a team", async () => {
    await film.chapter("11. Work as a team", "What an editor saves runs only after a review");
    await menu(page, "People").click();
    await button(page, "Add a person").click();
    await fillInMai(page);
    await film.say("Mai is an editor. Editors make jobs, and change those of their own team.");
    await page.getByRole("dialog").getByRole("button", { name: "Add" }).click();
    await expect(page.getByRole("row", { name: /Mai/ })).toBeVisible();
    await menu(page, "Worksheets").click(); // where the next person starts
    await page.getByRole("button", { name: /^Sign out/ }).click();
    await signIn(page, MAI);
    await film.say("Now we are Mai. People and reviews are only for admins, so they are not in the menu.");
    await openJob(page, "Orders per city");
    await page.getByRole("link", { name: "Edit" }).click();
    await film.type(PER_CITY.replace("\nGROUP", "\nWHERE status = 'delivered'\nGROUP"));
    await page.getByLabel("What changes").fill("Only what was delivered");
    await button(page, "Save version").click();
    await expect(page.getByText(/waits for a review/).first()).toBeVisible();
    await film.say("Mai’s version waits for a review. The old version runs on meanwhile.");
    await page.getByRole("button", { name: /^Sign out/ }).click();
    await signIn(page, ADMIN);
    await menu(page, "Reviews").click();
    await expect(page.getByRole("article").first()).toBeVisible();
    await film.say("The admin sees what is different, and approves it or sends it back with a comment.");
    await film.picture("review");
    await button(page, "Approve").click();
    await expect(page.getByText("Nothing waits for you")).toBeVisible();
    await menu(page, "Audit log").click();
    await film.say("The audit log says who did what, and when.");
    await film.picture("audit");
  });

  await test.step("operate", async () => {
    await film.chapter("12. Look after it", "For the data team");
    await menu(page, "Operations").click();
    await expect(page.getByRole("region", { name: "Jobs cluster" })).toContainText(/slots used/);
    await film.say("How full the clusters are, jobs with a problem, and the last alerts.");
    await film.picture("operations");
    await openJob(page, "Orders per city");
    await page.getByRole("tab", { name: "Metrics" }).click();
    await film.wait(() =>
      expect(page.getByRole("img", { name: /^Rows per second/ })).toBeVisible({ timeout: 100_000 }),
    );
    await film.say("Each job has charts: rows per second, messages that wait, and how busy it is.");
    await film.picture("metrics");
    await menu(page, "Lake").click();
    await button(page, "lake_orders").click();
    await button(page, "Merge files now").click();
    // The platform may have merged them by itself just before.
    const mine = page
      .getByRole("dialog")
      .getByRole("row", { name: /Merge files.*admin@/ })
      .first();
    await film.wait(() => expect(mine).toContainText("Succeeded", { timeout: 90_000 }));
    await film.say("Many small files become few large ones. The platform also does this by itself.");
    await film.picture("lake");
    await page.keyboard.press("Escape");
    await film.chapter("That is the whole way", "Topic → live SQL → tested job → lake, for the whole team");
  });
  await film.stop();
});
