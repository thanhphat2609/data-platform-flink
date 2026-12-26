// Records the demo: a film with chapters and captions, and the pictures of docs/guides/demo.md.
import { mkdirSync, writeFileSync } from "node:fs";
import type { Page } from "@playwright/test";
import { editor } from "./helpers";

const FILM = "test-results/demo";
// The recorder writes "Click getByRole(...)" at the bottom, very small. scripts/demo_film.py cuts that strip off.
const STRIP = 32;
const CAPTION = `position:fixed;left:0;right:0;bottom:${STRIP + 24}px;margin:auto;width:fit-content;max-width:900px;
  padding:12px 22px;border-radius:10px;background:rgba(15,23,42,.94);color:#fff;text-align:center;
  font:500 19px/1.4 system-ui,sans-serif`;

/** The recorder takes the size of the window. With this one the film is 1920 wide, and sharp. */
export const WINDOW = [`--window-size=1280,${720 + STRIP}`, "--force-device-scale-factor=1.5"];

export class Camera {
  private started = 0;
  private readonly chapters: { title: string; at: number }[] = [];
  private readonly waits: { from: number; to: number }[] = [];

  constructor(private readonly page: Page) {}

  async start() {
    mkdirSync(FILM, { recursive: true });
    await this.page.screencast.start({
      path: `${FILM}/demo.webm`,
      size: { width: 1920, height: 1.5 * (720 + STRIP) },
      quality: 95,
    });
    this.started = Date.now();
    await this.page.screencast.showActions({ duration: 700, fontSize: 1, position: "bottom-right" });
  }

  async chapter(title: string, description: string) {
    this.chapters.push({ title, at: this.now() });
    await this.page.screencast.showChapter(title, { description, duration: 3500 });
    await this.page.waitForTimeout(400);
  }

  /** Show a sentence, long enough to read it. */
  async say(text: string) {
    const caption = await this.page.screencast.showOverlay(`<div style="${CAPTION}">${text}</div>`);
    await this.page.waitForTimeout(1500 + text.length * 50);
    await caption.dispose();
  }

  /** The film goes faster while this is waiting for Flink. */
  async wait(until: () => Promise<unknown>) {
    const from = this.now();
    await until();
    this.waits.push({ from, to: this.now() });
    await this.page.waitForTimeout(800);
  }

  /** Write into the editor, line by line. */
  async type(text: string) {
    const lines = text.split("\n");
    for (let last = 1; last <= lines.length; last += 1) {
      await editor(this.page).fill(lines.slice(0, last).join("\n"));
      await this.page.waitForTimeout(250);
    }
    await this.page.waitForTimeout(400);
    await this.page.keyboard.press("Escape"); // closes the list of names
  }

  async picture(name: string) {
    const clip = { x: 0, y: 0, width: 1280, height: 720 };
    await this.page.screenshot({ path: `../../docs/images/demo/${name}.png`, clip });
  }

  async stop() {
    await this.page.waitForTimeout(1500);
    await this.page.screencast.stop();
    const { chapters, waits } = this;
    writeFileSync(`${FILM}/demo.json`, JSON.stringify({ chapters, waits, seconds: this.now() }));
  }

  private now = () => (Date.now() - this.started) / 1000;
}
