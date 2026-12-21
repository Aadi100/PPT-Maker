// Optional browser check: drives the real web page in headless Chromium, clicks through create, outline,
// editor, pricing, account and decks at desktop and phone sizes, saves screenshots and lists page errors.
// Setup once:  npm install @sparticuz/chromium puppeteer-core
// Run (app on port 8080):  node scripts/ui_check.mjs /tmp/ui-shots [dark]
import chromium from "@sparticuz/chromium";
import puppeteer from "puppeteer-core";
const out = process.argv[2] || "/tmp/rs/ui"; const dark = process.argv[3] === "dark";
import fs from "fs"; fs.mkdirSync(out, { recursive: true });
const browser = await puppeteer.launch({ args: chromium.args, executablePath: await chromium.executablePath(), headless: true });
const errors = [];
async function run(width, height, tag) {
  const page = await browser.newPage();
  page.on("pageerror", (e) => errors.push(tag + ": " + e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push(tag + " console: " + m.text()); });
  await page.setViewport({ width, height, deviceScaleFactor: 1 });
  if (dark) await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "dark" }]);
  await page.goto((process.env.BASE_URL || "http://127.0.0.1:8080/"), { waitUntil: "networkidle0" });
  await page.screenshot({ path: `${out}/${tag}-1-create.png`, fullPage: true });
  await page.type("#topic", "Solar power for small shops in Pakistan");
  await page.click("#btnOutline");
  await page.waitForSelector("#v-outline:not(.hidden)", { timeout: 15000 });
  await page.screenshot({ path: `${out}/${tag}-2-outline.png`, fullPage: true });
  await page.click("#olMake");
  await new Promise((r) => setTimeout(r, 1200));
  await page.screenshot({ path: `${out}/${tag}-2b-progress.png`, fullPage: false });
  await page.waitForSelector("#v-editor:not(.hidden)", { timeout: 90000 });
  await new Promise((r) => setTimeout(r, 4000));
  await page.screenshot({ path: `${out}/${tag}-3-editor.png`, fullPage: false });
  const n = await page.$$eval(".thumb", (x) => x.length);
  if (n > 3) { await page.evaluate(() => document.querySelectorAll(".thumb")[2].click()); await new Promise((r) => setTimeout(r, 1500)); }
  await page.screenshot({ path: `${out}/${tag}-4-editor2.png`, fullPage: false });
  await page.evaluate(() => document.querySelector('[data-go="pricing"]').click());
  await new Promise((r) => setTimeout(r, 800));
  await page.screenshot({ path: `${out}/${tag}-5-pricing.png`, fullPage: true });
  await page.evaluate(() => document.querySelector('[data-go="account"]').click());
  await new Promise((r) => setTimeout(r, 800));
  await page.keyboard.press("Escape");
  await page.screenshot({ path: `${out}/${tag}-7-account.png`, fullPage: true });
  await page.evaluate(() => document.querySelector('[data-go="decks"]').click());
  await new Promise((r) => setTimeout(r, 800));
  await page.screenshot({ path: `${out}/${tag}-6-decks.png`, fullPage: true });
  await page.close();
}
await run(1440, 900, "desk");
await run(390, 844, "phone");
await browser.close();
console.log("errors:", errors.length ? errors : "none");
