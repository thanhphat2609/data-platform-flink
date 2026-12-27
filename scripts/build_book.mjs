// Makes the book in docs/book: an EPUB for e-readers, with covers. Needs pandoc, and the browser of apps/web.
// Run from the repository root: node scripts/build_book.mjs [folder for the result]
import { execFileSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const { chromium } = createRequire(resolve("apps/web/package.json"))("@playwright/test");
const BOOK = "docs/book";
// The part of each picture of the demo that matters: left, top, width, height. All of it is too small to read there.
const PARTS = {
  "add-table": [380, 60, 1060, 1020],
  "live-sql": [705, 0, 1215, 840],
  join: [705, 0, 1215, 780],
  job: [370, 20, 1540, 690],
  test: [370, 370, 1540, 570],
  "went-back": [370, 380, 1540, 580],
  "batch-copy": [380, 80, 1520, 520],
  "batch-tasks": [380, 80, 1520, 720],
  "batch-result": [705, 0, 1215, 830],
  function: [380, 130, 1090, 950],
  review: [370, 20, 1540, 710],
  operations: [370, 20, 1540, 590],
  lake: [295, 130, 1330, 715],
  "flink-overview": [400, 110, 1520, 620],
  "azure-lake": [40, 150, 1840, 500],
};
const out = resolve(process.argv[2] ?? "dist");
const work = mkdtempSync(join(tmpdir(), "book-"));
mkdirSync(out, { recursive: true });

const browser = await chromium.launch();

/** Draw a picture on a page of this size, and save it, or only a part of it. */
async function draw(file, type, target, width, height, { scale = 1, part } = {}) {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
  const source = `data:${type};base64,${readFileSync(file).toString("base64")}`;
  await page.setContent(
    `<body style="margin:0;overflow:hidden"><img src="${source}" style="display:block;width:${width}px">`,
  );
  await page.locator("img").evaluate((img) => img.decode());
  const jpeg = target.endsWith(".jpg") ? { type: "jpeg", quality: 88 } : {};
  const clip = part && { clip: { x: part[0], y: part[1], width: part[2], height: part[3] } };
  await page.screenshot({ path: join(work, target), ...jpeg, ...clip });
  await page.close();
}

const svg = "image/svg+xml";
await draw(`${BOOK}/cover.svg`, svg, "cover.jpg", 1600, 2560);
await draw(`${BOOK}/back-cover.svg`, svg, "back-cover.jpg", 1600, 2560);
for (const name of readdirSync(`${BOOK}/images`)) {
  const [, width, height] = readFileSync(`${BOOK}/images/${name}`, "utf8").match(/viewBox="0 0 (\d+) (\d+)"/);
  await draw(`${BOOK}/images/${name}`, svg, name.replace(".svg", ".png"), +width, +height, { scale: 1.5 });
}

const chapters = readdirSync(BOOK).filter((name) => /^\d.*\.md$/.test(name));
for (const chapter of chapters) {
  const text = readFileSync(`${BOOK}/${chapter}`, "utf8");
  for (const [, name] of text.matchAll(/\]\(\.\.\/images\/demo\/([\w-]+)\.png\)/g))
    await draw(`docs/images/demo/${name}.png`, "image/png", `${name}.jpg`, 1920, 1080, { part: PARTS[name] });
  const local = text
    .replace(/\]\(images\/([\w-]+)\.svg\)/g, "]($1.png)")
    .replace(/\]\(\.\.\/images\/demo\/([\w-]+)\.png\)/g, "]($1.jpg)");
  writeFileSync(join(work, chapter), local);
}
await browser.close();

copyFileSync(`${BOOK}/style.css`, join(work, "style.css"));
writeFileSync(join(work, "99-back.md"), "# Back cover\n\n![](back-cover.jpg)\n");
const target = join(out, "Streams and Icebergs.epub");
const details = ["title=Streams and Icebergs", "subtitle=Flink at Grab, Iceberg at Netflix, and what we built"];
details.push("author=Data Platform Flink", "lang=en", "date=2026-12-27");
const options = ["--toc", "--toc-depth=1", "--epub-cover-image=cover.jpg", "--css=style.css"];
const metadata = details.flatMap((detail) => ["--metadata", detail]);
execFileSync("pandoc", ["-o", target, ...options, ...metadata, ...chapters, "99-back.md"], { cwd: work });
console.log(target);
