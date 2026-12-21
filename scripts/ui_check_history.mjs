// Optional browser check of version history. Run (app on port 8080): node scripts/ui_check_history.mjs /tmp/ui-hist
import chromium from "@sparticuz/chromium";
import puppeteer from "puppeteer-core";
import fs from "fs";
const out = process.argv[2] || "/tmp/rs/ui10"; fs.mkdirSync(out, { recursive: true });
const BASE = process.env.BASE_URL || "http://127.0.0.1:8080";
const browser = await puppeteer.launch({ args: chromium.args, executablePath: await chromium.executablePath(), headless: true });
const errors = []; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const p = await browser.newPage(); p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => { if (m.type() === "error") errors.push("console: " + m.text()); });
await p.setViewport({ width: 1440, height: 900 });
await p.goto(BASE + "/", { waitUntil: "networkidle0" });
await p.type("#topic", "Starting a home bakery in Lahore");
await p.click("#btnMake");
await p.waitForSelector("#v-editor:not(.hidden)", { timeout: 90000 }); await sleep(3000);
const original = await p.$eval("#deckTitle", (e) => e.value);
// change slide 2 with the AI, so a copy is kept first
const thumbs = await p.$$(".thumb"); await thumbs[1].click(); await sleep(400);
await p.click('[data-tab="ai"]'); await sleep(300);
const chips = await p.$$("#aiChips .chip"); await chips[0].click();
await sleep(3500);
// edit the deck title
await p.click("#deckTitle", { clickCount: 3 }); await p.type("#deckTitle", "My renamed deck"); await sleep(2500);
await p.click("#histBtn"); await p.waitForSelector(".hist-item"); await sleep(400);
const rows = await p.$$eval(".hist-item", (r) => r.map((x) => x.querySelector(".hist-when").textContent + " | " + x.querySelector(".hist-why").textContent));
console.log("versions:", JSON.stringify(rows));
await (await p.$("#histDlg")).screenshot({ path: `${out}/history.png` });
// bring back the first draft (last row)
const btns = await p.$$(".hist-item button"); await btns[btns.length - 1].click();
await p.waitForFunction(() => !document.querySelector("#histDlg").open, { timeout: 15000 }); await sleep(2500);
console.log("title after restore:", await p.$eval("#deckTitle", (e) => e.value), "| original:", original);
await p.click("#histBtn"); await p.waitForSelector(".hist-item"); await sleep(300);
console.log("top after restore:", await p.$eval(".hist-item .hist-why", (e) => e.textContent));
await p.click("#histClose");
// Urdu dialog
await p.evaluate(() => localStorage.setItem("rs-ui", "ur")); await p.reload({ waitUntil: "networkidle0" }); await sleep(2500);
await p.click("#histBtn"); await p.waitForSelector(".hist-item"); await sleep(400);
await (await p.$("#histDlg")).screenshot({ path: `${out}/history-urdu.png` });
await p.evaluate(() => localStorage.setItem("rs-ui", "en"));
await browser.close();
console.log("errors", errors.length ? errors : "none");
