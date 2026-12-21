// Optional browser check of the brand logo upload. Needs the server started with RS_ADMIN_TOKEN=uitest-admin.
// Run: LOGO=/path/to/logo.png node scripts/ui_check_logo.mjs /tmp/ui-logo
import chromium from "@sparticuz/chromium";
import puppeteer from "puppeteer-core";
import fs from "fs";
const out = process.argv[2] || "/tmp/rs/ui8"; fs.mkdirSync(out, { recursive: true });
const BASE = process.env.BASE_URL || "http://127.0.0.1:8080";
const LOGO = process.env.LOGO || "/tmp/rs/acme-logo.png";
const browser = await puppeteer.launch({ args: chromium.args, executablePath: await chromium.executablePath(), headless: true });
const errors = []; const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const p = await browser.newPage(); p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => { if (m.type() === "error") errors.push("console: " + m.text()); });
await p.setViewport({ width: 1440, height: 900 });
await p.goto(BASE + "/", { waitUntil: "networkidle0" });
await p.evaluate(async () => {
  await fetch("/api/auth/signup", { method: "POST", headers: { "X-RS": "1", "Content-Type": "application/json" }, body: JSON.stringify({ email: "brand@x.co", password: "longpassword1" }) });
  await fetch("/api/admin/plan", { method: "POST", headers: { Authorization: "Bearer uitest-admin", "Content-Type": "application/json" }, body: JSON.stringify({ email: "brand@x.co", plan: "pro" }) });
});
await p.goto(BASE + "/#/account", { waitUntil: "networkidle0" }); await sleep(600);
const input = await p.$("#bLogoFile"); await input.uploadFile(LOGO);
await p.waitForFunction(() => !document.querySelector("#bLogoImg").classList.contains("hidden") && document.querySelector("#bLogoImg").naturalWidth > 0, { timeout: 15000 });
console.log("logo preview shown", await p.$eval("#bLogoImg", (i) => i.naturalWidth));
await (await p.$("#brandCard")).screenshot({ path: `${out}/brand-card.png` });
await p.goto(BASE + "/", { waitUntil: "networkidle0" });
await p.type("#topic", "Acme water filters for homes");
await p.click("#btnMake");
await p.waitForSelector("#v-editor:not(.hidden)", { timeout: 90000 }); await sleep(4000);
await p.screenshot({ path: `${out}/editor-with-logo.png` });
const thumbs = await p.$$(".thumb"); await thumbs[2].click(); await sleep(1500);
await p.screenshot({ path: `${out}/editor-with-logo-3.png` });
// remove the logo again
await p.goto(BASE + "/#/account", { waitUntil: "networkidle0" }); await sleep(500);
await p.click("#bLogoDel"); await sleep(800);
console.log("after remove hidden:", await p.$eval("#bLogoImg", (i) => i.classList.contains("hidden")));
await browser.close();
console.log("errors", errors.length ? errors : "none");
