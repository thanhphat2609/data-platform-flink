// The end of the demo. On Azure, Flink and the storage themselves show first what the jobs did.
import { expect, type Page } from "@playwright/test";
import { ACCOUNT, blobs, type Blob } from "./azure";
import type { Camera } from "./camera";

const FLINK = process.env.DPF_FLINK_URL ?? "http://localhost:8082";

export async function finish(page: Page, film: Camera) {
  if (ACCOUNT) await proof(page, film);
  await film.chapter("That is the whole way", "Topic → live SQL → tested job → lake, for the whole team");
}

async function proof(page: Page, film: Camera) {
  await film.chapter("13. It is real", "Flink's own page on the master, and the files in Azure");
  await page.goto(`${FLINK}/#/overview`);
  await expect(page.getByText("Orders per city v2").first()).toBeVisible();
  await film.say("This is Flink itself, on the master machine. These jobs run now.");
  await film.picture("flink-overview");
  await page.goto(`${FLINK}/#/job/completed`);
  await expect(page.getByText("Sales per tier: total").first()).toBeVisible();
  await film.say("And these are over: old versions, tests, and the tasks of the batch jobs.");
  await film.picture("flink-completed");
  await page.goto(`${FLINK}/#/job/running`);
  await page.getByText("Keep all orders v1").first().click();
  await expect(page.getByText("Checkpoints", { exact: true }).first()).toBeVisible();
  await page.waitForTimeout(2500);
  await film.say("One job from the inside: it reads Kafka and writes into the lake.");
  await page.goto(`${FLINK}/#/task-manager`);
  await expect(page.getByRole("row")).not.toHaveCount(0);
  await page.waitForTimeout(1500);
  await film.say("The work is done by two other machines: the workers, each with its own address.");
  await film.picture("flink-workers");
  await storage(
    page,
    film,
    "flink-lake",
    "The rows of the lake are in Azure. This list comes from Azure Blob Storage itself.",
  );
  await film.picture("azure-lake");
  await storage(
    page,
    film,
    "flink-state",
    "The saved states of the jobs are there too, so another worker can go on with them.",
  );
}

async function storage(page: Page, film: Camera, container: string, caption: string) {
  const files = await blobs(container);
  expect(files.length).toBeGreaterThan(0);
  await page.goto("about:blank");
  await page.setContent(listing(container, files));
  await film.say(caption);
}

/** A plain page with the newest files. */
function listing(container: string, files: Blob[]) {
  const newest = [...files].sort((a, b) => Date.parse(b.changed) - Date.parse(a.changed)).slice(0, 14);
  const size = files.reduce((sum, file) => sum + file.bytes, 0);
  const row = ({ name, bytes, changed }: Blob) =>
    `<tr><td>${name}</td><td>${bytes.toLocaleString("en")}</td><td>${changed}</td></tr>`;
  return `<style>
      body { font: 14px system-ui, sans-serif; margin: 28px 36px; color: #1f2937 }
      h1 { font-size: 21px; margin: 0 0 6px }
      table { border-collapse: collapse; width: 100%; margin-top: 16px; table-layout: fixed }
      th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid #e5e7eb }
      td:first-child { font: 12px monospace; white-space: nowrap; overflow: hidden; text-overflow: ellipsis }
      th:nth-child(2) { width: 90px } th:nth-child(3) { width: 230px }
    </style>
    <h1>https://${ACCOUNT}.blob.core.windows.net/${container}</h1>
    ${files.length.toLocaleString("en")} files, ${(size / 1e6).toFixed(1)} MB. The newest:
    <table><tr><th>Name</th><th>Bytes</th><th>Last modified</th></tr>${newest.map(row).join("")}</table>`;
}
