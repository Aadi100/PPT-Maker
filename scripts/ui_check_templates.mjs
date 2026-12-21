// Optional browser check of starter templates and pasting a spreadsheet into a chart.
// Run (app on port 8080): node scripts/ui_check_templates.mjs /tmp/ui-tpl
import chromium from "@sparticuz/chromium";
import puppeteer from "puppeteer-core";
import fs from "fs";
const out = process.argv[2] || "/tmp/rs/ui7"; fs.mkdirSync(out, { recursive: true });
const BASE = process.env.BASE_URL || "http://127.0.0.1:8080";
const browser = await puppeteer.launch({ args: chromium.args, executablePath: await chromium.executablePath(), headless: true });
const errors = []; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const p = await browser.newPage(); p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => { if (m.type() === "error") errors.push("console: " + m.text()); });
await p.setViewport({ width: 1440, height: 900 });
await p.goto(BASE + "/", { waitUntil: "networkidle0" });
await p.waitForSelector(".tpl");
console.log("templates:", await p.$$eval(".tpl b", (b) => b.map((x) => x.textContent).join(", ")));
await p.click('.tpl[data-key="pitch"]'); await sleep(300);
console.log("slides", await p.$eval("#slides", (e) => e.textContent), "tone", await p.$eval("#tone", (e) => e.value),
  "placeholder", await p.$eval("#topic", (e) => e.placeholder));
await p.evaluate(() => window.scrollTo(0, 250)); await sleep(200);
await p.screenshot({ path: `${out}/template-picked.png` });
await p.click('.tpl[data-key="pitch"]'); await sleep(200);
console.log("cleared:", await p.$eval("#slides", (e) => e.textContent), await p.$eval("#tplNote", (e) => e.className));
await p.click('.tpl[data-key="report"]');
await p.type("#topic", "Solar panels for 20 village schools");
await p.click("#btnMake");
await p.waitForSelector("#v-editor:not(.hidden)", { timeout: 90000 }); await sleep(3000);
const layouts = await p.evaluate(async () => { const id = location.hash.split("/").pop(); const d = await (await fetch(`/api/decks/${id}`, { headers: { "X-RS": "1" } })).json(); return (d.deck || d).slides.map((s) => s.layout); });
console.log("deck layouts:", layouts.join(","));
// pick slide 5, turn into chart, paste a table copied from a spreadsheet
const thumbs = await p.$$(".thumb"); await thumbs[4].click(); await sleep(500);
await p.select("#layout", "chart"); await sleep(800);
const ta = await p.evaluateHandle(() => [...document.querySelectorAll("#fields .field")].find((f) => f.querySelector("label")?.textContent === "Data").querySelector("textarea"));
await p.evaluate((el) => { el.focus(); const dt = new DataTransfer(); dt.setData("text/plain", "Term\tSchools\tStudents\nTerm 1\t5\t1,200\nTerm 2\t12\t2,900\nTerm 3\t20\t4,800\n");
  el.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true })); }, ta);
await sleep(300);
console.log("textarea now:", JSON.stringify(await p.evaluate((el) => el.value, ta)));
await p.waitForFunction(() => document.querySelector("#saveState")?.textContent.includes("Saved"), { timeout: 15000 }).catch(() => {});
await sleep(6000);
const ch = await p.evaluate(async () => { const id = location.hash.split("/").pop(); const d = await (await fetch(`/api/decks/${id}`, { headers: { "X-RS": "1" } })).json(); return (d.deck || d).slides[4]; });
console.log("saved slide 5:", ch.layout, JSON.stringify(ch.chart));
await p.screenshot({ path: `${out}/chart-pasted.png` });
await browser.close();
console.log("errors", errors.length ? errors : "none");
// Urdu view of the template picker
{
  const b2 = await puppeteer.launch({ args: chromium.args, executablePath: await chromium.executablePath(), headless: true });
  const q = await b2.newPage(); await q.setViewport({ width: 1440, height: 900 });
  q.on("pageerror", (e) => console.log("ur error", e.message));
  await q.goto(BASE + "/", { waitUntil: "networkidle0" }); await q.evaluate(() => localStorage.setItem("rs-ui", "ur"));
  await q.reload({ waitUntil: "networkidle0" }); await q.waitForSelector(".tpl"); await q.click('.tpl[data-key="lesson"]');
  await q.evaluate(() => window.scrollTo(0, 280)); await sleep(300);
  await q.screenshot({ path: `${out}/template-urdu.png` });
  const q2 = await b2.newPage(); await q2.setViewport({ width: 390, height: 844 });
  await q2.goto(BASE + "/", { waitUntil: "networkidle0" }); await q2.evaluate(() => localStorage.setItem("rs-ui", "en")); await q2.reload({ waitUntil: "networkidle0" });
  await q2.waitForSelector(".tpl"); await q2.click('.tpl[data-key="marketing"]'); await q2.evaluate(() => document.querySelector("#tplBlock").scrollIntoView());
  await sleep(300); await q2.screenshot({ path: `${out}/template-phone.png` });
  await b2.close();
}
