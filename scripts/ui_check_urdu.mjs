import chromium from "@sparticuz/chromium";
import puppeteer from "puppeteer-core";
import fs from "fs";
// Optional browser check of the Urdu interface. Run (app on port 8080): node scripts/ui_check_urdu.mjs /tmp/ui-ur
const out = process.argv[2] || "/tmp/ui-ur"; fs.mkdirSync(out, { recursive: true });
const BASE = process.env.BASE_URL || "http://127.0.0.1:8080";
const browser = await puppeteer.launch({ args: chromium.args, executablePath: await chromium.executablePath(), headless: true });
const errors = []; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function page(w, h, dark) {
  const p = await browser.newPage(); p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => { if (m.type() === "error") errors.push("console: " + m.text()); });
  await p.setViewport({ width: w, height: h });
  if (dark) await p.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "dark" }]);
  return p;
}
let p = await page(1440, 900, false);
await p.goto(BASE + "/", { waitUntil: "networkidle0" });
console.log("errs0", JSON.stringify(errors));
await Promise.all([p.waitForNavigation({ waitUntil: "networkidle0" }), p.click("#langBtn")]);
console.log("dir", await p.$eval("html", (h) => h.dir), "deckLang", await p.$eval("#language", (e) => e.dataset.value));
await p.screenshot({ path: `${out}/ur-create.png` });
// english left over in visible text
const left = await p.evaluate(() => {
  const res = new Set(); const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while ((n = w.nextNode())) { const s = n.nodeValue.trim(); const el = n.parentElement;
    if (!s || !/[A-Za-z]{3,}/.test(s) || !el || el.closest("script,style,[data-no-i18n],.hidden")) continue;
    const r = el.getBoundingClientRect(); if (!r.width) continue; res.add(s); }
  return [...res];
});
console.log("english left:", JSON.stringify(left));
await p.type("#topic", "گھریلو بیکری کا کاروباری منصوبہ");
await p.click("#btnMake");
await p.waitForSelector("#v-editor:not(.hidden)", { timeout: 90000 });
await sleep(4500);
await p.screenshot({ path: `${out}/ur-editor.png` });
const left2 = await p.evaluate(() => {
  const res = new Set(); const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while ((n = w.nextNode())) { const s = n.nodeValue.trim(); const el = n.parentElement;
    if (!s || !/[A-Za-z]{3,}/.test(s) || !el || el.closest("script,style,[data-no-i18n],.hidden")) continue;
    const r = el.getBoundingClientRect(); if (!r.width) continue; res.add(s); }
  return [...res];
});
console.log("editor english left:", JSON.stringify(left2));
for (const tab of ["ai", "pic", "check"]) { const b = await p.$(`[data-tab="${tab}"]`); if (b) { await b.click(); await sleep(600); await p.screenshot({ path: `${out}/ur-tab-${tab}.png` }); } }
await p.click("#dlBtn"); await sleep(300); await p.screenshot({ path: `${out}/ur-dl.png` }); await p.keyboard.press("Escape");
await p.goto(BASE + "/#/pricing", { waitUntil: "networkidle0" }); await sleep(800);
await p.screenshot({ path: `${out}/ur-pricing.png`, fullPage: true });
await p.goto(BASE + "/#/decks", { waitUntil: "networkidle0" }); await sleep(800);
await p.screenshot({ path: `${out}/ur-decks.png` });
await p.close();
p = await page(390, 844, true);
await p.goto(BASE + "/", { waitUntil: "networkidle0" });
await p.evaluate(() => localStorage.setItem("rs-ui", "ur")); await p.reload({ waitUntil: "networkidle0" });
await p.screenshot({ path: `${out}/ur-phone.png`, fullPage: true });
// switch back
await Promise.all([p.waitForNavigation({ waitUntil: "networkidle0" }), p.click("#langBtn")]);
console.log("back dir", await p.$eval("html", (h) => h.dir), await p.$eval("#h-create", (h) => h.textContent));
p = await page(1280, 800, false);
await p.goto(BASE + "/", { waitUntil: "networkidle0" });
await p.evaluate(() => localStorage.setItem("rs-ui", "ur"));
const shareUrl = await p.evaluate(async () => { const d = await (await fetch("/api/decks", { headers: { "X-RS": "1" } })).json(); const id = (d.decks || d)[0].id;
  const r = await (await fetch(`/api/decks/${id}/share`, { method: "POST", headers: { "X-RS": "1", "Content-Type": "application/json" }, body: JSON.stringify({ allow_download: true }) })).json(); return r.url; });
console.log("share", shareUrl);
await p.goto(shareUrl.replace(/^https?:\/\/[^/]+/, BASE), { waitUntil: "networkidle0" }); await sleep(1500);
await p.screenshot({ path: `${out}/ur-viewer.png` });
await p.close();
await browser.close();
console.log("errors", errors.length ? errors : "none");
