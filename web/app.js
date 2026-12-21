"use strict";
/* Radixyn Slides web app. Plain JS, no build step. */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ic = (name, cls = "icon") => `<svg class="${cls}" aria-hidden="true"><use href="/icons.svg#i-${name}"/></svg>`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const LAYOUTS = { title: "Cover", agenda: "Agenda", section: "Section divider", bullets: "Bullet points", bullets_image: "Bullets and picture", image_full: "Full-page picture", two_column: "Two columns", comparison: "Comparison", icon_grid: "Icon cards", stats: "Big numbers", process: "Steps", timeline: "Timeline", quote: "Quote", statement: "Big statement", team: "Team", pricing: "Pricing", table: "Table", chart: "Chart", closing: "Closing" };
const ITEM_LAYOUTS = ["icon_grid", "stats", "process", "timeline", "two_column", "team", "pricing"];
const LANG_NAMES = { en: "English", ur: "اردو", roman_ur: "Roman Urdu" };
const IDEAS = ["Business plan for a home bakery", "Climate change for class 8", "Pitch for a food delivery app", "پاکستان میں فری لانسنگ", "Digital marketing for small shops"];
const AI_CHIPS = ["Make it shorter", "Simpler words", "More detail", "Turn into icon cards", "Turn into steps", "More persuasive", "Translate to Urdu", "Translate to English"];

let ME = null, THEMES = [], BILLING = null, TEMPLATES = [];
$("#langLabel").innerHTML = LANG.cur === "ur" ? '<span class="ll-full">English</span><span class="ll-short">EN</span>' : "اردو";
$("#langBtn").onclick = () => setLang(LANG.cur === "ur" ? "en" : "ur");
const form = { theme: "auto", slides: 8, source: null, template: "" };
let outline = null;

/* ---------------- starter templates ---------------- */
const TOPIC_PH = () => $("#topic").dataset.ph || ($("#topic").dataset.ph = $("#topic").getAttribute("placeholder"));
function renderTemplates() {
  const row = $("#tplRow"); if (!row) return; TOPIC_PH(); row.innerHTML = "";
  const ur = LANG.cur === "ur";
  TEMPLATES.forEach((t, i) => {
    const b = document.createElement("button"); b.className = "tpl"; b.type = "button"; b.dataset.key = t.key; b.setAttribute("data-no-i18n", "");
    b.setAttribute("aria-pressed", String(form.template === t.key)); b.title = ur ? t.blurb_ur : t.blurb;
    b.innerHTML = `<span class="tpl-n">${String(i + 1).padStart(2, "0")}</span><b>${esc(ur ? t.name_ur : t.name)}</b><small>${esc(tr("{n} slides", { n: t.slides }))}</small>`;
    b.onclick = () => pickTemplate(form.template === t.key ? "" : t.key);
    row.append(b);
  });
  let note = $("#tplNote"); if (!note) { note = document.createElement("div"); note.id = "tplNote"; note.className = "tpl-note"; $("#tplBlock").append(note); }
  const t = TEMPLATES.find((x) => x.key === form.template);
  note.classList.toggle("hidden", !t);
  if (t) note.innerHTML = `<span class="xs subtle">${tr("Slide order")}</span><span class="layouts" data-no-i18n>${(ur ? t.titles_ur : t.titles).map((x) => `<span>${esc(x)}</span>`).join("")}</span>`;
}
function pickTemplate(key) {
  form.template = key;
  const t = TEMPLATES.find((x) => x.key === key), ur = LANG.cur === "ur";
  if (t) {
    const mx = ME ? ME.limits.max_slides : 10;
    form.slides = Math.min(t.slides, mx); $("#tone").value = t.tone;
    $("#topic").setAttribute("placeholder", ur ? t.ask_ur : t.ask);
  } else { form.slides = 8; $("#topic").setAttribute("placeholder", TOPIC_PH()); }
  paintSlides(); renderTemplates(); $("#topic").focus();
}

/* ---------------- pasted tables (Excel, Google Sheets) ---------------- */
function tabsToPipes(t) { return t.replace(/\r/g, "").split("\n").filter((r) => r.trim()).map((r) => r.split("\t").map((c) => c.trim()).join(" | ")).join("\n"); }
function toNum(c) {
  const s = String(c ?? "").replace(/[,\s]/g, "").replace(/^(rs\.?|pkr|usd|\$|€|£)/i, "").replace(/%$/, "");
  if (!/^[-+]?\d*\.?\d+(e[-+]?\d+)?$/i.test(s)) return null; return parseFloat(s);
}
function fmtNum(v) { return v === undefined || v === null ? "" : String(v); }
function parseChartTable(text, ch) {
  const rows = lines(text).map((r) => (r.includes("\t") ? r.split("\t") : r.split(/\s*\|\s*|\s*;\s*/)).map((x) => x.trim())).filter((r) => r.length >= 2);
  if (!rows.length) return { categories: [], series: [{ name: "Series 1", values: [] }] };
  const head = rows[0].slice(1).every((c) => c && toNum(c) === null) ? rows.shift() : null;
  const cols = Math.min(4, Math.max(...rows.map((r) => r.length)) - 1);
  const series = [];
  for (let j = 1; j <= cols; j++) series.push({ name: (head && head[j]) || (cols === 1 ? (ch.series[0]?.name || "Series 1") : `Series ${j}`), values: rows.map((r) => toNum(r[j]) ?? 0) });
  const out = { categories: rows.map((r) => r[0]).slice(0, 12), series: series.map((se) => ({ ...se, values: se.values.slice(0, 12) })) };
  if (!ch.unit && rows.some((r) => r.slice(1).some((c) => /%\s*$/.test(c)))) out.unit = "%";
  return out;
}

/* ---------------- basics ---------------- */
async function api(path, opts = {}) {
  const o = { method: opts.method || "GET", headers: { "X-RS": "1" }, credentials: "same-origin" };
  if (opts.json !== undefined) { o.body = JSON.stringify(opts.json); o.headers["Content-Type"] = "application/json"; }
  if (opts.form) o.body = opts.form;
  const r = await fetch(path, o);
  let data = null;
  try { data = await r.json(); } catch { data = null; }
  if (!r.ok) {
    const msg = (data && (data.error || (typeof data.detail === "string" ? data.detail : null))) || `Something went wrong (${r.status}).`;
    const e = new Error(msg); e.status = r.status; throw e;
  }
  return data;
}
function toast(msg, kind = "ok", ms = 3600) {
  const t = document.createElement("div");
  t.className = "toast" + (kind === "err" ? " err-t" : "");
  t.innerHTML = (kind === "err" ? ic("x", "icon icon-sm") : kind === "busy" ? ic("loader-circle", "icon icon-sm spin") : ic("circle-check", "icon icon-sm")) + `<span>${esc(msg)}</span>`;
  $("#toasts").append(t);
  setTimeout(() => t.remove(), ms);
  return t;
}
function setSeg(el, v) { el.dataset.value = v; $$("button", el).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === v))); }
$$(".seg").forEach((el) => el.addEventListener("click", (e) => { const b = e.target.closest("button[data-v]"); if (b) { setSeg(el, b.dataset.v); el.dispatchEvent(new Event("change")); } }));
if (LANG.cur === "ur") setSeg($("#language"), "ur");

/* ---------------- routing ---------------- */
const VIEWS = ["create", "outline", "progress", "editor", "decks", "pricing", "account"];
function show(view) {
  VIEWS.forEach((v) => $("#v-" + v).classList.toggle("hidden", v !== view));
  $$(".nav-item").forEach((n) => n.toggleAttribute("aria-current", n.dataset.go === view || (view === "editor" && n.dataset.go === "decks")));
  $(".foot").classList.toggle("hidden", view === "editor");
  window.scrollTo(0, 0);
}
async function route() {
  const h = location.hash.replace(/^#\/?/, "");
  closeMenus();
  if (h.startsWith("deck/")) return openDeck(h.slice(5));
  if (ED.deck) await ED.flush();
  if (h === "decks") { show("decks"); return loadDecks(); }
  if (h === "pricing") { show("pricing"); return loadPricing(); }
  if (h === "account") { show("account"); return loadAccount(); }
  if (h === "outline" && outline) { show("outline"); return renderOutline(); }
  show("create");
}
function go(view) { const h = "#/" + (view === "create" ? "" : view); if (location.hash === h) route(); else location.hash = h; }
window.addEventListener("hashchange", route);
document.addEventListener("click", (e) => { const g = e.target.closest("[data-go]"); if (g) { e.preventDefault(); go(g.dataset.go); } });

/* ---------------- theme (light/dark) ---------------- */
function paintThemeBtn() { $("#themeBtn").innerHTML = ic(document.documentElement.dataset.theme === "dark" ? "sun" : "moon"); }
$("#themeBtn").addEventListener("click", () => {
  const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = t; localStorage.setItem("rs-theme", t); paintThemeBtn();
});
paintThemeBtn();

/* ---------------- account ---------------- */
async function loadMe() {
  ME = await api("/api/me");
  const L = ME.limits, used = ME.usage.decks || 0;
  $("#planName").textContent = L.name[0].toUpperCase() + L.name.slice(1);
  $("#planMeter").style.width = Math.min(100, (used / L.decks_per_month) * 100) + "%";
  const left = Math.max(0, L.decks_per_month - used);
  $("#usageLine").innerHTML = `${ic("zap", "icon icon-sm")}<span>${tr("{n} of {m} decks left this month", { n: `<b>${left}</b>`, m: L.decks_per_month })}</span>`;
  form.slides = Math.min(form.slides, L.max_slides); paintSlides();
  const btn = $("#authBtn");
  if (ME.guest) { btn.className = "btn btn-secondary btn-sm"; btn.innerHTML = `${ic("log-in", "icon icon-sm")}<span>Log in</span>`; }
  else { btn.className = "btn btn-ghost btn-sm"; btn.innerHTML = `<span class="brand-mark" style="width:26px;height:26px;border-radius:50%;font-size:12px">${esc(ME.email[0].toUpperCase())}</span>${ic("chevron-down", "icon icon-sm")}`; $("#umEmail").textContent = ME.email; }
}
let authMode = "login";
function openAuth(mode = "login", why = "") {
  authMode = mode; setSeg($("#authMode"), mode); paintAuth();
  $("#authSub").textContent = why || "One Radixyn account works in every Radixyn tool.";
  $("#authErr").textContent = ""; $("#authDlg").showModal(); $("#aEmail").focus();
}
function paintAuth() {
  $("#authTitle").textContent = authMode === "signup" ? "Create your account" : "Welcome back";
  $("#authSubmit").textContent = authMode === "signup" ? "Create account" : "Log in";
  $("#aPass").autocomplete = authMode === "signup" ? "new-password" : "current-password";
}
$("#authMode").addEventListener("change", () => { authMode = $("#authMode").dataset.value; paintAuth(); });
$("#authCancel").addEventListener("click", () => $("#authDlg").close());
$("#authForm").addEventListener("submit", async (e) => {
  e.preventDefault(); $("#authErr").textContent = "";
  try {
    await api(authMode === "signup" ? "/api/auth/signup" : "/api/auth/login", { method: "POST", json: { email: $("#aEmail").value, password: $("#aPass").value } });
    $("#authDlg").close(); await loadMe();
    toast(authMode === "signup" ? "Account created. Your decks are saved to it." : "You're logged in.");
    route();
  } catch (err) { $("#authErr").textContent = err.message; }
});
function closeMenus() { $$(".menu").forEach((m) => m.classList.add("hidden")); $("#dlBtn").setAttribute("aria-expanded", "false"); }
document.addEventListener("click", (e) => { if (!e.target.closest(".menu") && !e.target.closest("#authBtn") && !e.target.closest("#dlBtn")) closeMenus(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenus(); });
$("#authBtn").addEventListener("click", () => { if (!ME || ME.guest) return openAuth("login"); $("#userMenu").classList.toggle("hidden"); });
$("#logoutBtn").addEventListener("click", async () => { await api("/api/auth/logout", { method: "POST" }); location.hash = ""; location.reload(); });

/* ---------------- create ---------------- */
(LANG.cur === "ur" ? ["گھریلو بیکری کا کاروباری منصوبہ", "آٹھویں جماعت کے لیے موسمیاتی تبدیلی", "کھانا پہنچانے والی ایپ کی پِچ", "پاکستان میں فری لانسنگ", "چھوٹی دکانوں کے لیے ڈیجیٹل مارکیٹنگ"] : IDEAS).forEach((i) => { const b = document.createElement("button"); b.className = "chip" + (/[\u0600-\u06FF]/.test(i) ? " ur" : ""); b.textContent = i; b.onclick = () => { $("#topic").value = i; $("#topic").focus(); countChars(); }; $("#ideas").append(b); });
function countChars() { const n = $("#topic").value.length; $("#charCount").textContent = n > 400 ? `${n.toLocaleString()} characters: used as your source text` : ""; }
$("#topic").addEventListener("input", countChars);
$("#topic").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("#btnMake").click(); });
function paintSlides() { $("#slides").textContent = form.slides; $("#slidesHint").textContent = ME ? tr("Up to {n} on your plan", { n: ME.limits.max_slides }) : ""; }
$("#slMinus").onclick = () => { form.slides = Math.max(3, form.slides - 1); paintSlides(); };
$("#slPlus").onclick = () => { const mx = ME ? ME.limits.max_slides : 10; if (form.slides >= mx) return toast(tr("Your plan allows up to {n} slides. Upgrade for more.", { n: mx }), "err"); form.slides++; paintSlides(); };

function renderThemes() {
  const box = $("#themes"); box.innerHTML = "";
  const auto = form.theme === "auto";
  const cur = auto ? null : (typeof themeOf === "function" && themeOf(form.theme)) || THEMES[0];
  const featured = !auto && THEMES.some((t) => t.key === cur.key);
  const list = auto || featured ? THEMES : [cur, ...THEMES];     // every designed template, art ones first
  const a = document.createElement("button"); a.type = "button"; a.className = "theme-opt"; a.setAttribute("aria-pressed", String(auto));
  a.innerHTML = `<div class="auto-tile"><b>${esc(tr("Auto"))}</b></div><span>${esc(tr("Fits your topic"))}</span>`;
  a.onclick = () => { form.theme = "auto"; renderThemes(); };
  box.append(a);
  list.forEach((t) => {
    const b = document.createElement("button"); b.type = "button"; b.className = "theme-opt";
    const isF = THEMES.some((x) => x.key === t.key);
    b.setAttribute("aria-pressed", String(!auto && t.key === cur.key));
    b.innerHTML = `${isF ? `<img src="/themes/${t.key}-1.jpg" alt="" loading="lazy">` : miniSlide(t, "Aa")}<span>${esc(t.name)}</span>`;
    b.onclick = () => { form.theme = t.key; renderThemes(); };
    box.append(b);
  });
  $("#thPrev1").classList.toggle("hidden", !featured); $("#thPrev2").classList.toggle("hidden", !featured);
  $("#thPrevMini").classList.toggle("hidden", featured);
  document.querySelector(".theme-preview .row2").classList.toggle("hidden", !featured);
  if (featured) { $("#thPrev1").src = `/themes/${cur.key}-1.jpg`; $("#thPrev2").src = `/themes/${cur.key}-2.jpg`; }
  else if (auto) $("#thPrevMini").innerHTML = `<div class="auto-prev"><span class="section-title">${esc(tr("Auto"))}</span><b>${esc(tr("A template picked for your topic"))}</b><span class="small muted">${esc(tr("A bakery gets warm colours, a lesson gets a classroom look, a bank pitch gets calm blues. Change it any time in the editor."))}</span></div>`;
  else $("#thPrevMini").innerHTML = miniSlide(cur, $("#topic").value.trim().slice(0, 40) || "Your presentation");
  $("#themeName").textContent = auto ? tr("Auto") : cur.name;
  paintEdTheme();
}
function paintEdTheme(key) {
  key = key || (ED.deck ? ED.deck.theme : form.theme);
  const extra = THEMES.some((t) => t.key === key) ? [] : [themeOf(key) || { key, name: tr("Custom theme") }];
  $("#edTheme").innerHTML = extra.concat(THEMES).map((t) => `<option value="${t.key}">${esc(t.name)}</option>`).join("") +
    `<option value="__browse">${esc(tr("Browse all templates…"))}</option>`;
  $("#edTheme").value = key;
}
$("#browseThemes").onclick = () => openGallery(form.theme === "auto" ? "radixyn" : form.theme, (t) => { form.theme = t.key; renderThemes(); toast(tr("Template set: {n}", { n: t.name })); });

$("#btnFile").addEventListener("click", () => $("#file").click());
$("#file").addEventListener("change", (e) => e.target.files[0] && uploadSource(e.target.files[0]));
$("#fileClear").addEventListener("click", () => { form.source = null; $("#fileChip").classList.add("hidden"); $("#btnFile").classList.remove("hidden"); $("#topic").placeholder = "What is your presentation about?"; $("#file").value = ""; });
let dragDepth = 0;
window.addEventListener("dragenter", (e) => { if ($("#v-create").classList.contains("hidden") || !e.dataTransfer.types.includes("Files")) return; dragDepth++; $("#dropOverlay").classList.remove("hidden"); });
window.addEventListener("dragleave", () => { if (--dragDepth <= 0) { dragDepth = 0; $("#dropOverlay").classList.add("hidden"); } });
window.addEventListener("dragover", (e) => e.preventDefault());
window.addEventListener("drop", (e) => { e.preventDefault(); dragDepth = 0; $("#dropOverlay").classList.add("hidden"); if (!$("#v-create").classList.contains("hidden") && e.dataTransfer.files[0]) uploadSource(e.dataTransfer.files[0]); });
async function uploadSource(f) {
  const t = toast(tr("Reading {n}…", { n: f.name }), "busy", 60000);
  const fd = new FormData(); fd.append("file", f);
  try {
    const r = await api("/api/sources", { method: "POST", form: fd });
    form.source = r;
    $("#fileName").textContent = `${r.filename} · ${r.pages} page${r.pages === 1 ? "" : "s"}`;
    $("#fileChip").classList.remove("hidden"); $("#btnFile").classList.add("hidden");
    $("#topic").placeholder = "Optional: what should the deck focus on? For example: a 10-minute summary for my class";
  } catch (err) { toast(err.message, "err", 6000); } finally { t.remove(); $("#file").value = ""; }
}
function formBody() {
  const text = $("#topic").value.trim();
  const b = { template: form.template, slides: form.slides, language: $("#language").dataset.value, tone: $("#tone").value, detail: $("#detail").dataset.value, audience: $("#audience").value.trim(), theme: form.theme, images: $("#images").checked, videos: $("#images").checked && $("#videos").checked };
  if (form.source) { b.source_id = form.source.source_id; b.topic = text.slice(0, 1900); }
  else if (text.length > 400) { b.text = text; b.topic = ""; }
  else b.topic = text;
  if (!b.topic && !b.source_id && !b.text) throw new Error("Describe your topic or upload a file first.");
  return b;
}
$("#btnOutline").addEventListener("click", async () => {
  let b; try { b = formBody(); } catch (e) { $("#topic").focus(); return toast(e.message, "err"); }
  const btn = $("#btnOutline"); btn.disabled = true; btn.innerHTML = `${ic("loader-circle", "icon icon-sm spin")}Planning…`;
  try { outline = await api("/api/outline", { method: "POST", json: b }); outline._body = b; go("outline"); }
  catch (e) { toast(e.message, "err", 6000); }
  finally { btn.disabled = false; btn.innerHTML = `${ic("list-ordered", "icon icon-sm")}Review outline first`; }
});
$("#btnMake").addEventListener("click", () => { let b; try { b = formBody(); } catch (e) { $("#topic").focus(); return toast(e.message, "err"); } startJob("/api/decks", b, "Making your deck", DECK_STEPS); });

/* ---------------- outline ---------------- */
function renderOutline() {
  $("#olTitle").value = outline.title;
  const ol = $("#olList"); ol.innerHTML = "";
  outline.slides.forEach((s, i) => {
    const li = document.createElement("li"); li.className = "ol-item"; li.draggable = true; li.dataset.i = i;
    li.innerHTML = `<span class="ol-grip" title="Drag to reorder">${ic("grip-vertical", "icon icon-sm")}</span><span class="ol-num">${i + 1}</span>
      <div class="ol-body"><input class="input" value="${esc(s.title)}" aria-label="Title of slide ${i + 1}">${s.points && s.points.length ? `<div class="ol-points">${esc(s.points.join(" · "))}</div>` : ""}</div>
      <select class="select" aria-label="Layout of slide ${i + 1}">${Object.entries(LAYOUTS).map(([k, v]) => `<option value="${k}" ${k === s.layout ? "selected" : ""}>${v}</option>`).join("")}</select>
      <div class="ol-actions"><button class="btn btn-ghost btn-icon btn-sm" data-a="up" aria-label="Move up">${ic("arrow-up", "icon icon-sm")}</button><button class="btn btn-ghost btn-icon btn-sm" data-a="down" aria-label="Move down">${ic("arrow-down", "icon icon-sm")}</button><button class="btn btn-danger btn-icon btn-sm" data-a="del" aria-label="Remove slide">${ic("x", "icon icon-sm")}</button></div>`;
    $("input", li).oninput = (e) => (s.title = e.target.value);
    $("select", li).onchange = (e) => (s.layout = e.target.value);
    li.addEventListener("click", (e) => {
      const a = e.target.closest("[data-a]")?.dataset.a; if (!a) return;
      const L = outline.slides;
      if (a === "up" && i > 0) [L[i - 1], L[i]] = [L[i], L[i - 1]];
      else if (a === "down" && i < L.length - 1) [L[i + 1], L[i]] = [L[i], L[i + 1]];
      else if (a === "del") { if (L.length <= 3) return toast("A deck needs at least 3 slides.", "err"); L.splice(i, 1); }
      renderOutline();
    });
    li.addEventListener("dragstart", (e) => { li.classList.add("drag"); e.dataTransfer.setData("text/plain", String(i)); });
    li.addEventListener("dragend", () => li.classList.remove("drag"));
    li.addEventListener("dragover", (e) => { e.preventDefault(); li.classList.add("over"); });
    li.addEventListener("dragleave", () => li.classList.remove("over"));
    li.addEventListener("drop", (e) => { e.preventDefault(); const from = +e.dataTransfer.getData("text/plain"); const [m] = outline.slides.splice(from, 1); outline.slides.splice(i, 0, m); renderOutline(); });
    ol.append(li);
  });
  const b = outline._body || {};
  $("#sumSlides").textContent = outline.slides.length; $("#sumLang").textContent = LANG_NAMES[b.language] || "English";
  $("#sumTone").textContent = $("#tone").selectedOptions[0].textContent; $("#sumTheme").textContent = form.theme === "auto" ? tr("Auto: fits your topic") : (themeOf(form.theme) || {}).name || "";
}
$("#olAdd").addEventListener("click", () => {
  if (outline.slides.length >= ME.limits.max_slides) return toast(tr("Your plan allows up to {n} slides. Upgrade for more.", { n: ME.limits.max_slides }), "err");
  outline.slides.splice(outline.slides.length - 1, 0, { title: "New slide", layout: "bullets", points: [] }); renderOutline();
  $$("#olList input")[outline.slides.length - 2].select();
});
$("#olMake").addEventListener("click", () => {
  outline.title = $("#olTitle").value.trim() || outline.title;
  const b = { ...(outline._body || formBody()) }; const o = { ...outline }; delete o._body; b.outline = o;
  startJob("/api/decks", b, "Writing your slides", DECK_STEPS);
});

/* ---------------- jobs ---------------- */
const DECK_STEPS = ["Planning the outline", "Writing slides", "Finding images", "Building the PowerPoint file", "Drawing slide previews"];
const COPY_STEPS = ["Translating", "Building the PowerPoint file", "Drawing slide previews"];
async function startJob(path, body, title, steps) {
  $("#progTitle").textContent = title; $("#progMsg").textContent = "Starting…"; $("#progBar").style.width = "2%";
  $("#progSteps").innerHTML = steps.map((s) => `<li><span class="dot">${ic("check", "icon icon-sm")}</span>${esc(s)}</li>`).join("");
  show("progress");
  try {
    const r = await api(path, { method: "POST", json: body });
    const j = await pollJob(r.job_id, steps);
    loadMe();
    location.hash = "#/deck/" + (j.deck_id || r.deck_id);
  } catch (e) {
    toast(e.message, "err", 7000);
    if (e.status === 429 && ME && ME.guest) openAuth("signup", "You've made 3 decks today. Create a free account to keep going.");
    go(path.includes("translate") ? "decks" : "create");
  }
}
async function pollJob(jid, steps) {
  for (;;) {
    const j = await api("/api/jobs/" + jid);
    $("#progBar").style.width = Math.max(2, Math.round(j.progress * 100)) + "%";
    $("#progBarWrap").setAttribute("aria-valuenow", Math.round(j.progress * 100));
    if (j.message) $("#progMsg").textContent = j.message + "…";
    let k = steps.indexOf(j.message); if (k < 0 && j.progress >= 0.2) k = steps.indexOf("Writing slides");
    $$("#progSteps li").forEach((li, i) => { li.classList.toggle("done", (k >= 0 && i < k) || j.status === "done"); li.classList.toggle("now", i === k && j.status !== "done"); });
    if (j.status === "done") return j;
    if (j.status === "failed") throw new Error(j.error || "The deck could not be made.");
    await sleep(800);
  }
}

/* ---------------- editor ---------------- */
const ED = { deck: null, rev: 0, cur: 0, saved: "", past: [], future: [], timer: null, saving: null, noPreview: false, tab: "content" };
async function openDeck(id) {
  if (ED.deck && ED.deck.id !== id) await ED.flush();
  show("editor");
  try {
    const d = await api("/api/decks/" + id);
    ED.rev = d.rev; delete d.rev; ED.deck = d; ED.saved = JSON.stringify(d); ED.past = []; ED.future = []; ED.cur = 0;
    await ensureTheme(d.theme);
    $("#deckTitle").value = d.title; paintEdTheme(d.theme); $("#trLang").value = d.language === "en" ? "ur" : "en";
    $("#dlPptx").href = `/api/decks/${id}/export.pptx`; $("#dlPdf").href = `/api/decks/${id}/export.pdf`;
    setState("saved"); renderEditor(true); runCheck();
  } catch (e) { toast(e.message, "err"); go("decks"); }
}
function setState(s) {
  const m = { saved: [ic("circle-check", "icon icon-sm"), "Saved"], dirty: ["", "Unsaved changes"], saving: [ic("loader-circle", "icon icon-sm spin"), "Saving…"], error: [ic("x", "icon icon-sm"), "Not saved"] }[s];
  $("#saveState").innerHTML = m[0] + m[1]; $("#undoBtn").disabled = !ED.past.length; $("#redoBtn").disabled = !ED.future.length;
}
const previewURL = (n) => `/api/decks/${ED.deck.id}/preview/${n}.png?v=${ED.rev}`;
function renderFilm() {
  const film = $("#film"); film.innerHTML = "";
  ED.deck.slides.forEach((s, i) => {
    const b = document.createElement("button"); b.className = "thumb"; b.setAttribute("aria-current", String(i === ED.cur)); b.draggable = true;
    b.setAttribute("aria-label", `Slide ${i + 1}: ${s.title}`);
    b.innerHTML = `<b>${i + 1}</b><span class="frame">${ED.noPreview ? `<span class="fb">${slideHTML(s, i)}</span>` : `<img alt="" loading="lazy" src="${previewURL(i + 1)}">`}</span>`;
    if (!ED.noPreview) $("img", b).onerror = () => previewFailed();
    b.onclick = () => select(i);
    b.addEventListener("dragstart", (e) => { b.classList.add("drag"); e.dataTransfer.setData("text/plain", String(i)); });
    b.addEventListener("dragend", () => b.classList.remove("drag"));
    b.addEventListener("dragover", (e) => { e.preventDefault(); b.classList.add("over"); });
    b.addEventListener("dragleave", () => b.classList.remove("over"));
    b.addEventListener("drop", (e) => { e.preventDefault(); const from = +e.dataTransfer.getData("text/plain"); if (from === i) return; const [m] = ED.deck.slides.splice(from, 1); ED.deck.slides.splice(i, 0, m); ED.cur = i; commit(true); });
    film.append(b);
  });
  const add = document.createElement("button"); add.className = "film-add"; add.innerHTML = `${ic("plus", "icon icon-sm")}New slide`;
  add.onclick = () => { ED.deck.slides.splice(ED.cur + 1, 0, blankSlide()); ED.cur++; commit(true); };
  film.append(add);
}
async function previewFailed() {
  if (ED.noPreview || ED.checkingPreview) return; ED.checkingPreview = true;
  const r = await fetch(previewURL(1)); ED.checkingPreview = false;
  if (r.status === 503) { ED.noPreview = true; renderEditor(); }
}
function renderCanvas() {
  const s = ED.deck.slides[ED.cur]; const c = $("#canvas");
  $("#slideBadge").textContent = `${tr("Slide {n} of {m}", { n: ED.cur + 1, m: ED.deck.slides.length })} · ${tr(LAYOUTS[s.layout] || s.layout)}`;
  if (ED.noPreview) {
    // without LibreOffice on the server only a text sketch can be drawn here; the download has the full design
    c.innerHTML = `<div class="fb">${slideHTML(s, ED.cur)}</div><div class="nopv">${ic("eye", "icon icon-sm")}<span>${esc(tr("This is a quick sketch. Your download has the full template design. Install LibreOffice on the server to see the real slides here."))}</span></div>`;
    return;
  }
  if (!$("#canvasImg")) c.innerHTML = `<img id="canvasImg" alt=""><div class="veil hidden" id="veil">${ic("loader-circle", "icon icon-sm spin")}Updating preview</div>`;
  const img = $("#canvasImg"), url = previewURL(ED.cur + 1);
  img.alt = `Slide ${ED.cur + 1}: ${s.title}`;
  if (img.dataset.src !== url) { $("#veil").classList.remove("hidden"); img.dataset.src = url; const pre = new Image(); pre.onload = () => { if (img.dataset.src === url) { img.src = url; $("#veil").classList.add("hidden"); } }; pre.onerror = () => { $("#veil").classList.add("hidden"); previewFailed(); }; pre.src = url; }
}
function renderEditor(full = true) {
  if (full) renderFilm();
  renderCanvas(); renderInspector();
}
function select(i) {
  ED.cur = Math.max(0, Math.min(i, ED.deck.slides.length - 1));
  $$(".thumb").forEach((t, k) => t.setAttribute("aria-current", String(k === ED.cur)));
  $$(".thumb")[ED.cur]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  renderCanvas(); renderInspector();
}
function renderInspector() {
  const s = ED.deck.slides[ED.cur];
  $("#lookBtn").classList.toggle("hidden", !LOOKS[s.layout]);
  $("#layout").innerHTML = Object.entries(LAYOUTS).map(([k, v]) => `<option value="${k}" ${k === s.layout ? "selected" : ""}>${v}</option>`).join("");
  $("#sTitle").value = s.title; $("#notes").value = s.notes || ""; $("#imgQuery").value = s.image_query || "";
  $("#sTitle").dir = $("#notes").dir = ED.deck.language === "ur" ? "rtl" : "auto";
  const im = s.image;
  const vd = s.video;
  $("#imgCredit").textContent = (im ? (im.license === "Uploaded" ? tr("Your own picture.") : `${im.title || "Photo"} by ${im.creator || "unknown"}, ${im.license}. ${tr("Credited in the deck.")}`) : tr("This slide has no picture.")) +
    (vd ? " " + tr("Video clip by {c}, {l}.", { c: vd.creator || "unknown", l: vd.license }) : "");
  $("#vidQuery").value = s.image_query || ""; $("#vidDel").disabled = !vd;
  renderFields(s);
}
const lines = (v) => v.split("\n").map((x) => x.trim()).filter(Boolean);
function field(label, value, onInput, opts = {}) {
  const w = document.createElement("div"); w.className = "field";
  const id = "f" + Math.random().toString(36).slice(2, 8);
  w.innerHTML = `<label class="label" for="${id}">${esc(label)}</label>` + (opts.rows ? `<textarea class="textarea" id="${id}" rows="${opts.rows}"></textarea>` : `<input class="input" id="${id}">`) + (opts.hint ? `<span class="hint">${esc(opts.hint)}</span>` : "");
  const el = $("input,textarea", w); el.value = value ?? ""; el.dir = "auto"; el.oninput = () => { onInput(el.value); edited(); };
  $("#fields").append(w); return el;
}
function itemEditors(s) {
  const L = s.layout, wrap = document.createElement("div"); wrap.className = "panel-group";
  const head = document.createElement("div"); head.className = "label"; head.textContent = { stats: "Numbers", timeline: "Events", process: "Steps", two_column: "Columns", icon_grid: "Cards", team: "People", pricing: "Price tiers" }[L]; wrap.append(head);
  s.items.forEach((it, k) => {
    const box = document.createElement("div"); box.className = "item-ed";
    box.innerHTML = `<div class="row"><span class="tag">${k + 1}</span>${["stats", "timeline", "pricing"].includes(L) ? `<input class="input" data-k="value" placeholder="${{ stats: "e.g. 42%", timeline: "Date or year", pricing: "Rs 2,000/mo" }[L]}" style="width:120px">` : ""}<input class="input" data-k="title" placeholder="${{ team: "Name", pricing: "Tier name" }[L] || "Title"}"><button class="btn btn-ghost btn-icon btn-sm" aria-label="Remove">${ic("x", "icon icon-sm")}</button></div>
      <textarea class="textarea" data-k="text" rows="${L === "pricing" ? 4 : 2}" placeholder="${{ team: "Role", pricing: "Features, one per line" }[L] || "Short text"}"></textarea>${L === "icon_grid" ? `<input class="input" data-k="icon" placeholder="Icon keyword, e.g. shield">` : ""}`;
    $$("[data-k]", box).forEach((el) => { el.value = it[el.dataset.k] || ""; el.dir = "auto"; el.oninput = () => { it[el.dataset.k] = el.value; edited(); }; });
    $("button", box).onclick = () => { s.items.splice(k, 1); commit(); renderFields(s); };
    wrap.append(box);
  });
  const max = L === "two_column" ? 2 : L === "pricing" ? 4 : 6;
  if (s.items.length < max) { const add = document.createElement("button"); add.className = "btn btn-secondary btn-sm"; add.style.alignSelf = "flex-start"; add.innerHTML = `${ic("plus", "icon icon-sm")}Add`; add.onclick = () => { s.items.push({ title: "", text: "", icon: "", value: "" }); renderFields(s); }; wrap.append(add); }
  $("#fields").append(wrap);
}
function renderFields(s) {
  $("#fields").innerHTML = "";
  const L = s.layout;
  if (["title", "closing", "section", "image_full", "statement"].includes(L)) field({ image_full: "Caption", statement: "Supporting line" }[L] || "Subtitle", s.subtitle, (v) => (s.subtitle = v));
  if (["bullets", "bullets_image", "agenda", "chart"].includes(L)) field(L === "chart" ? "Points beside the chart" : "Points", s.bullets.join("\n"), (v) => (s.bullets = lines(v)), { rows: 6, hint: "One per line." });
  if (ITEM_LAYOUTS.includes(L)) itemEditors(s);
  if (L === "comparison") {
    field("Left heading", s.left?.title, (v) => (s.left = { ...(s.left || {}), title: v }));
    field("Left points", s.left_bullets.join("\n"), (v) => (s.left_bullets = lines(v)), { rows: 4 });
    field("Right heading", s.right?.title, (v) => (s.right = { ...(s.right || {}), title: v }));
    field("Right points", s.right_bullets.join("\n"), (v) => (s.right_bullets = lines(v)), { rows: 4 });
  }
  if (L === "quote") { field("Quote", s.quote, (v) => (s.quote = v), { rows: 3 }); field("Who said it", s.quote_author, (v) => (s.quote_author = v)); }
  if (L === "table") {
    const ta = field("Table", s.table.map((r) => r.join(" | ")).join("\n"), (v) => (s.table = lines(v).map((r) => r.split("|").map((x) => x.trim()))), { rows: 6, hint: "Paste straight from Excel or Google Sheets, or type one row per line with cells split by |. The first row is the header." });
    ta.addEventListener("paste", (e) => { const t = e.clipboardData?.getData("text/plain"); if (!t || !t.includes("\t")) return; e.preventDefault(); ta.value = tabsToPipes(t); ta.dispatchEvent(new Event("input")); });
  }
  if (L === "chart") {
    const ch = s.chart || (s.chart = { type: "column", categories: [], series: [{ name: "Series 1", values: [] }], unit: "", source: "" });
    const w = document.createElement("div"); w.className = "field"; w.innerHTML = `<span class="label">Chart type</span><div class="seg">${["column", "bar", "line", "pie", "doughnut"].map((t) => `<button data-v="${t}" aria-pressed="${t === ch.type}">${t[0].toUpperCase() + t.slice(1)}</button>`).join("")}</div>`;
    $(".seg", w).addEventListener("click", (e) => { const b = e.target.closest("[data-v]"); if (!b) return; ch.type = b.dataset.v; setSeg($(".seg", w), ch.type); edited(); });
    $("#fields").append(w);
    const multi = ch.series.length > 1 || (ch.series[0] && ch.series[0].name && ch.series[0].name !== "Series 1");
    const shown = (multi ? [["", ...ch.series.map((se) => se.name)].join(" | ")] : []).concat(ch.categories.map((c, k) => [c, ...ch.series.map((se) => fmtNum(se.values[k]))].join(" | "))).join("\n");
    const ta = field("Data", shown, (v) => Object.assign(ch, parseChartTable(v, ch)), { rows: 6, hint: "Paste straight from Excel or Google Sheets, or type label | number per line. A first row of names makes several series." });
    ta.addEventListener("paste", (e) => { const t = e.clipboardData?.getData("text/plain"); if (!t || !t.includes("\t")) return; e.preventDefault(); ta.value = tabsToPipes(t); ta.dispatchEvent(new Event("input")); });
    field("Where the numbers come from", ch.source, (v) => (ch.source = v), { hint: "Shown under the chart. Leave empty and it says the figures are illustrative." });
  }
}
function blankSlide() { return { layout: "bullets", title: "New slide", subtitle: "", bullets: ["First point"], items: [], left: null, right: null, left_bullets: [], right_bullets: [], quote: "", quote_author: "", table: [], chart: null, image_query: "", image: null, icon: "", notes: "" }; }

/* saving: edits are saved a moment after you stop typing; structure changes save at once */
function edited() { setState("dirty"); clearTimeout(ED.timer); ED.timer = setTimeout(() => save(), 900); if (ED.noPreview) renderCanvas(); }
function commit(full = true) { clearTimeout(ED.timer); renderEditor(full); return save(); }
async function save(fromHistory = false) {
  clearTimeout(ED.timer);
  if (ED.saving) { await ED.saving; }
  const now = JSON.stringify(ED.deck);
  if (now === ED.saved) { setState("saved"); return; }
  if (!fromHistory) { ED.past.push(ED.saved); if (ED.past.length > 40) ED.past.shift(); ED.future = []; }
  setState("saving");
  ED.saving = (async () => {
    try {
      const d = await api("/api/decks/" + ED.deck.id, { method: "PUT", json: ED.deck });
      const n0 = ED.deck.slides.length;
      ED.rev = d.rev; delete d.rev;
      // keep what the user typed meanwhile; take the server's version only if nothing changed since
      // Keep the same deck object the form fields are bound to. Take the server's copy only if the server changed
      // something and nothing was typed meanwhile, and then redraw the form so it is bound to the new copy.
      const changedByServer = JSON.stringify(d) !== now;
      if (changedByServer && JSON.stringify(ED.deck) === now) { ED.deck = d; renderInspector(); }
      ED.saved = JSON.stringify(d);
      setState(JSON.stringify(ED.deck) === ED.saved ? "saved" : "dirty");
      if (d.slides.length !== n0) ED.cur = Math.min(ED.cur, d.slides.length - 1);
      renderFilm(); renderCanvas();
    } catch (e) { setState("error"); toast(e.message, "err"); }
    finally { ED.saving = null; }
  })();
  return ED.saving;
}
ED.flush = async () => { if (!ED.deck) return; clearTimeout(ED.timer); await save(); };
async function undo() { if (!ED.past.length) return; await ED.flush(); ED.future.push(ED.saved); ED.deck = JSON.parse(ED.past.pop()); ED.cur = Math.min(ED.cur, ED.deck.slides.length - 1); renderEditor(); await save(true); }
async function redo() { if (!ED.future.length) return; await ED.flush(); ED.past.push(ED.saved); ED.deck = JSON.parse(ED.future.pop()); renderEditor(); await save(true); }
$("#undoBtn").onclick = undo; $("#redoBtn").onclick = redo;
document.addEventListener("keydown", (e) => {
  if ($("#v-editor").classList.contains("hidden") || $("#authDlg").open || $("#shareDlg").open || $("#histDlg").open) return;
  const typing = e.target.closest("input,textarea,select");
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !typing) { e.preventDefault(); e.shiftKey ? redo() : undo(); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") { e.preventDefault(); ED.flush(); }
  if (!typing && (e.key === "ArrowDown" || e.key === "PageDown")) { e.preventDefault(); select(ED.cur + 1); }
  if (!typing && (e.key === "ArrowUp" || e.key === "PageUp")) { e.preventDefault(); select(ED.cur - 1); }
});
window.addEventListener("beforeunload", (e) => { if (ED.deck && JSON.stringify(ED.deck) !== ED.saved) { e.preventDefault(); e.returnValue = ""; } });

$("#deckTitle").addEventListener("input", (e) => { ED.deck.title = e.target.value; edited(); });
$("#edTheme").addEventListener("change", (e) => {
  if (e.target.value === "__browse") {
    paintEdTheme();
    openGallery(ED.deck.theme, (t) => { ED.deck.theme = t.key; paintEdTheme(t.key); commit(); });
    return;
  }
  ED.deck.theme = e.target.value; commit();
});
$("#sTitle").addEventListener("input", (e) => { ED.deck.slides[ED.cur].title = e.target.value; edited(); });
$("#notes").addEventListener("input", (e) => { ED.deck.slides[ED.cur].notes = e.target.value; edited(); });
$("#layout").addEventListener("change", (e) => {
  const s = ED.deck.slides[ED.cur], nl = e.target.value;
  if (ITEM_LAYOUTS.includes(nl) && !s.items.length && s.bullets.length) s.items = s.bullets.map((b) => ({ title: b.split(" ").slice(0, 4).join(" "), text: b, icon: b, value: "" }));
  if (!ITEM_LAYOUTS.includes(nl) && !s.bullets.length && s.items.length) s.bullets = s.items.map((x) => x.title + (x.text ? ": " + x.text : ""));
  s.layout = nl; s.variant = -1; commit(false);
});
/* layouts with more than one look; the server picks one when variant is -1 (same rule as here) */
const LOOKS = { bullets: 3, icon_grid: 2, stats: 2, title: 2, process: 2, timeline: 2, comparison: 2 };
function currentLook(i) {
  const s = ED.deck.slides[i], n = LOOKS[s.layout] || 1;
  if (s.variant >= 0) return s.variant % n;
  if (s.layout === "title" && ["clean", "rule"].includes((themeOf(ED.deck.theme) || {}).style)) return 0;
  if (s.layout === "title") return [...ED.deck.theme].reduce((a, c) => a + c.charCodeAt(0), 0) % n;
  return ED.deck.slides.slice(0, i).filter((x) => x.layout === s.layout).length % n;
}
$("#lookBtn").onclick = () => {
  const s = ED.deck.slides[ED.cur], n = LOOKS[s.layout] || 1, cur = currentLook(ED.cur);
  s.variant = (cur + 1) % n;
  commit(); toast(tr("Look {a} of {b}", { a: s.variant + 1, b: n }));
};
$("#sUp").onclick = () => { const a = ED.deck.slides, i = ED.cur; if (i > 0) { [a[i - 1], a[i]] = [a[i], a[i - 1]]; ED.cur--; commit(); } };
$("#sDown").onclick = () => { const a = ED.deck.slides, i = ED.cur; if (i < a.length - 1) { [a[i + 1], a[i]] = [a[i], a[i + 1]]; ED.cur++; commit(); } };
$("#sDup").onclick = () => { ED.deck.slides.splice(ED.cur + 1, 0, JSON.parse(JSON.stringify(ED.deck.slides[ED.cur]))); ED.cur++; commit(); };
$("#sDel").onclick = () => { if (ED.deck.slides.length <= 1) return; ED.deck.slides.splice(ED.cur, 1); ED.cur = Math.max(0, ED.cur - 1); commit(); toast("Slide deleted. Press Undo to bring it back."); };

$$(".tab[data-tab]").forEach((t) => t.addEventListener("click", () => {
  ED.tab = t.dataset.tab; $$(".tab[data-tab]").forEach((x) => x.setAttribute("aria-selected", String(x === t)));
  $$(".panel").forEach((p) => p.classList.toggle("hidden", p.dataset.panel !== ED.tab));
  if (ED.tab === "check") runCheck();
}));
AI_CHIPS.forEach((c) => { const b = document.createElement("button"); b.className = "chip"; b.innerHTML = c; b.onclick = () => aiRewrite(c); $("#aiChips").append(b); });
$("#aiGo").onclick = () => $("#aiInstr").value.trim() && aiRewrite($("#aiInstr").value.trim());
$("#aiInstr").addEventListener("keydown", (e) => e.key === "Enter" && $("#aiGo").click());
async function serverEdit(label, fn) {
  await ED.flush();
  const before = ED.saved; const t = toast(label, "busy", 60000);
  try { const r = await fn(); ED.past.push(before); ED.future = []; ED.rev = r.rev; return r; }
  catch (e) { toast(e.message, "err", 6000); return null; }
  finally { t.remove(); }
}
function applySlide(i, r) { const s = { ...r }; delete s.rev; ED.deck.slides[i] = s; ED.saved = JSON.stringify(ED.deck); setState("saved"); renderEditor(); }
async function aiRewrite(instr) {
  const i = ED.cur;
  const r = await serverEdit("Rewriting this slide…", () => api(`/api/decks/${ED.deck.id}/slides/${i}/rewrite`, { method: "POST", json: { instruction: instr } }));
  if (r) { applySlide(i, r); $("#aiInstr").value = ""; toast("Slide rewritten. Undo brings back the old one."); }
}
$("#insGo").onclick = async () => {
  const req = $("#insReq").value.trim(); if (!req) return $("#insReq").focus();
  const r = await serverEdit("Writing a new slide…", () => api(`/api/decks/${ED.deck.id}/slides/insert`, { method: "POST", json: { after: ED.cur, request: req } }));
  if (r) { ED.deck.slides.splice(r.index, 0, r.slide); ED.saved = JSON.stringify(ED.deck); ED.cur = r.index; $("#insReq").value = ""; setState("saved"); renderEditor(); }
};
$("#imgGo").onclick = async () => {
  const q = $("#imgQuery").value.trim(); if (!q) return $("#imgQuery").focus(); const i = ED.cur;
  const r = await serverEdit("Finding a free-to-use photo…", () => api(`/api/decks/${ED.deck.id}/slides/${i}/image/search`, { method: "POST", json: { query: q } }));
  if (r) applySlide(i, r);
};
$("#imgQuery").addEventListener("keydown", (e) => e.key === "Enter" && $("#imgGo").click());
$("#imgUpBtn").onclick = () => $("#imgUp").click();
$("#imgUp").addEventListener("change", async (e) => {
  const f = e.target.files[0]; if (!f) return; const fd = new FormData(); fd.append("file", f); const i = ED.cur;
  const r = await serverEdit("Adding your picture…", () => api(`/api/decks/${ED.deck.id}/slides/${i}/image`, { method: "POST", form: fd }));
  if (r) applySlide(i, r); e.target.value = "";
});
$("#imgDel").onclick = async () => { const i = ED.cur; if (!ED.deck.slides[i].image) return; const r = await serverEdit("Removing the picture…", () => api(`/api/decks/${ED.deck.id}/slides/${i}/image`, { method: "DELETE" })); if (r) applySlide(i, r); };
$("#vidGo").onclick = async () => {
  const q = $("#vidQuery").value.trim(); if (!q) return $("#vidQuery").focus(); const i = ED.cur;
  const r = await serverEdit("Finding a free-to-use video clip…", () => api(`/api/decks/${ED.deck.id}/slides/${i}/video/search`, { method: "POST", json: { query: q } }));
  if (r) applySlide(i, r);
};
$("#vidQuery").addEventListener("keydown", (e) => e.key === "Enter" && $("#vidGo").click());
$("#vidDel").onclick = async () => { const i = ED.cur; if (!ED.deck.slides[i].video) return; const r = await serverEdit("Removing the video clip…", () => api(`/api/decks/${ED.deck.id}/slides/${i}/video`, { method: "DELETE" })); if (r) applySlide(i, r); };
$("#trGo").onclick = async () => { await ED.flush(); startJob(`/api/decks/${ED.deck.id}/translate`, { language: $("#trLang").value }, tr("Making a copy in {n}", { n: $("#trLang").selectedOptions[0].textContent }), COPY_STEPS); };

async function runCheck() {
  if (!ED.deck) return;
  try {
    const q = await api(`/api/decks/${ED.deck.id}/quality`);
    $("#scoreRing").style.setProperty("--p", q.score); $("#scoreRing").textContent = q.score;
    $("#scoreTitle").textContent = q.issues.length ? (LANG.cur === "ur" ? tr("{n} things to look at", { n: q.issues.length }) : `${q.issues.length} thing${q.issues.length > 1 ? "s" : ""} to look at`) : "Ready to present";
    $("#issues").innerHTML = q.issues.length ? "" : `<p class="small muted">${ic("circle-check", "icon icon-sm")} No problems found on any slide.</p>`;
    q.issues.slice(0, 12).forEach((it) => { const b = document.createElement("button"); b.className = "issue"; b.innerHTML = `<b>${LANG.cur === "ur" ? "سلائیڈ " + it.slide : "Slide " + it.slide}</b><span>${esc(it.kind === "small_text" && LANG.cur === "ur" ? tr("Text is small; it may be hard to read.") : tr(it.message))}</span>`; b.onclick = () => select(it.slide - 1); $("#issues").append(b); });
  } catch { /* the check is a helper; ignore failures */ }
}
$("#qGo").onclick = async () => { await ED.flush(); runCheck(); };

$("#dlBtn").addEventListener("click", (e) => { e.stopPropagation(); const m = $("#dlMenu"); m.classList.toggle("hidden"); $("#dlBtn").setAttribute("aria-expanded", String(!m.classList.contains("hidden"))); });
for (const id of ["#dlPptx", "#dlPdf"]) $(id).addEventListener("click", async (e) => { if (JSON.stringify(ED.deck) !== ED.saved || ED.saving) { e.preventDefault(); await ED.flush(); location.href = e.currentTarget.href; } closeMenus(); });

/* share link */
function paintShare(st) {
  $("#shareOn").checked = st.shared; $("#shareBox").classList.toggle("hidden", !st.shared);
  $("#shareState").textContent = st.shared ? "On: anyone with the link can view" : "Off: only you can see this deck";
  if (st.shared) { $("#shareUrl").value = st.url; $("#shareDl").checked = st.allow_download; $("#shareViews").textContent = (LANG.cur === "ur" ? tr("Opened {n} times", { n: st.views }) : `Opened ${st.views} time${st.views === 1 ? "" : "s"}`); }
}
/* version history */
const HIST_WHY = { first_draft: "First draft", edit: "Saved while you edited", ai_rewrite: "Before the AI rewrote a slide", ai_insert: "Before the AI added a slide", picture: "Before a picture change", before_restore: "Before you brought back an earlier version" };
function whenText(sec) {
  const d = new Date(sec * 1000), now = new Date(), loc = LANG.cur === "ur" ? "ur-PK" : undefined;
  const time = d.toLocaleTimeString(loc, { hour: "numeric", minute: "2-digit", hour12: LANG.cur === "ur" ? false : undefined });
  if (d.toDateString() === now.toDateString()) return tr("Today, {n}", { n: time });
  return d.toLocaleDateString(loc, { day: "numeric", month: "short" }) + ", " + time;
}
async function paintHistory() {
  const box = $("#histList"); box.innerHTML = `<div class="hist-empty">${ic("loader-circle", "icon icon-sm spin")}</div>`;
  let v = [];
  try { v = (await api(`/api/decks/${ED.deck.id}/versions`)).versions; } catch (e) { box.innerHTML = `<div class="hist-empty">${esc(e.message)}</div>`; return; }
  if (!v.length) { box.innerHTML = `<div class="hist-empty">${esc(tr("No earlier versions yet."))}</div>`; return; }
  box.innerHTML = "";
  v.forEach((x) => {
    const row = document.createElement("div"); row.className = "hist-item";
    row.innerHTML = `<span class="hist-when"><bdi>${esc(whenText(x.at))}</bdi> · ${esc(tr("{n} slides", { n: x.slides }))}</span>
      <button class="btn btn-secondary btn-sm">${ic("rotate-ccw", "icon icon-sm")}${esc(tr("Bring back"))}</button>
      <span class="hist-why">${esc(tr(HIST_WHY[x.reason] || "Saved copy"))}</span>
      <span class="hist-titles" dir="auto" data-no-i18n>${esc(x.titles.join(" · "))}</span>`;
    $("button", row).onclick = () => restoreVersion(x);
    box.append(row);
  });
}
async function restoreVersion(x) {
  const t = toast(tr("Bringing back that version…"), "busy", 30000);
  try {
    await ED.flush();
    await api(`/api/decks/${ED.deck.id}/versions/${encodeURIComponent(x.id)}/restore`, { method: "POST" });
    $("#histDlg").close(); await openDeck(ED.deck.id);
    toast(tr("Earlier version is back. The version you had is saved in History."));
  } catch (e) { toast(e.message, "err"); } finally { t.remove(); }
}
$("#histBtn").onclick = async () => { await ED.flush(); $("#histDlg").showModal(); paintHistory(); };
$("#histClose").onclick = () => $("#histDlg").close();
$("#shareBtn").onclick = async () => { await ED.flush(); paintShare(await api(`/api/decks/${ED.deck.id}/share`)); $("#shareDlg").showModal(); };
$("#shareOn").onchange = async (e) => {
  try { paintShare(e.target.checked ? await api(`/api/decks/${ED.deck.id}/share`, { method: "POST", json: { allow_download: false } }) : await api(`/api/decks/${ED.deck.id}/share`, { method: "DELETE" })); }
  catch (err) { toast(err.message, "err"); e.target.checked = !e.target.checked; }
};
$("#shareDl").onchange = async (e) => { try { paintShare(await api(`/api/decks/${ED.deck.id}/share`, { method: "POST", json: { allow_download: e.target.checked } })); } catch (err) { toast(err.message, "err"); } };
$("#shareCopy").onclick = () => navigator.clipboard.writeText($("#shareUrl").value).then(() => toast("Link copied.")).catch(() => { $("#shareUrl").select(); });
$("#shareClose").onclick = () => $("#shareDlg").close();

/* present mode: full-screen slides, presenter view (notes, timer, next slide), audience window */
const PRES = { notesPt: Number(localStorage.getItem("rs-notes-pt")) || 22 };
function slideFrame(i) {
  return ED.noPreview ? `<div class="pv-frame"><span class="fb">${slideHTML(ED.deck.slides[i], i)}</span></div>` : `<div class="pv-frame"><img alt="" src="${previewURL(i + 1)}"></div>`;
}
$("#presentBtn").onclick = () => startPresenting(false);
$("#presenterBtn").onclick = () => startPresenting(true);
async function startPresenting(presenter) {
  await ED.flush();
  const n = ED.deck.slides.length, chan = "BroadcastChannel" in window ? new BroadcastChannel("rs-present-" + ED.deck.id) : null;
  let i = ED.cur, mode = presenter ? "presenter" : "slides", blank = false, audience = null;
  let started = Date.now(), pausedAt = 0, paused = 0, tick = null;
  const ov = document.createElement("div"); ov.className = "present"; ov.tabIndex = 0; ov.setAttribute("role", "dialog"); ov.setAttribute("aria-label", tr("Present"));
  const send = () => chan && chan.postMessage({ type: "show", url: ED.noPreview ? "" : previewURL(i + 1), i, n, blank });
  const elapsed = () => { const ms = (pausedAt || Date.now()) - started - paused; const sec = Math.max(0, Math.floor(ms / 1000)); return `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`; };
  const clock = () => new Date().toLocaleTimeString(LANG.cur === "ur" ? "ur-PK" : undefined, { hour: "numeric", minute: "2-digit", hour12: LANG.cur === "ur" ? false : undefined });
  function render() {
    const s = ED.deck.slides[i];
    if (mode === "slides") {
      ov.className = "present";
      ov.innerHTML = `${blank ? `<div class="pv-blank"></div>` : slideFrame(i)}<div class="pbar"><button data-a="prev" aria-label="${tr("Previous")}">${ic("chevron-left")}</button><span class="xs">${i + 1} / ${n}</span><button data-a="next" aria-label="${tr("Next")}">${ic("chevron-right")}</button><button data-a="presenter" aria-label="${tr("Presenter view")}" title="${tr("Presenter view")} (P)">${ic("notebook-text")}</button><button data-a="close" aria-label="${tr("Close")}">${ic("x")}</button></div>`;
    } else {
      ov.className = "present presenter";
      ov.innerHTML = `<header class="pv-top">
          <span class="pv-count">${esc(tr("Slide {n} of {m}", { n: i + 1, m: n }))}</span>
          <span class="pv-timer"><b id="pvTime">${elapsed()}</b><button data-a="pause" aria-label="${tr(pausedAt ? "Resume timer" : "Pause timer")}" title="${tr(pausedAt ? "Resume timer" : "Pause timer")}">${ic(pausedAt ? "play" : "pause", "icon icon-sm")}</button><button data-a="reset" aria-label="${tr("Restart timer")}" title="${tr("Restart timer")}">${ic("rotate-ccw", "icon icon-sm")}</button></span>
          <span class="pv-clock" id="pvClock" dir="ltr">${clock()}</span>
          <span class="spacer"></span>
          <button class="pv-btn" data-a="audience">${ic("monitor-up", "icon icon-sm")}<span>${tr(audience && !audience.closed ? "Audience window open" : "Open audience window")}</span></button>
          <button class="pv-btn" data-a="blank" aria-pressed="${blank}">${ic("eye-off", "icon icon-sm")}<span>${tr(blank ? "Show slide" : "Black screen")}</span></button>
          <button class="pv-btn" data-a="slides">${ic("maximize", "icon icon-sm")}<span>${tr("Slides only")}</span></button>
          <button class="pv-btn pv-x" data-a="close" aria-label="${tr("Close")}">${ic("x")}</button>
        </header>
        <div class="pv-main">
          <div class="pv-now">${blank ? `<div class="pv-frame pv-black"><span>${tr("The audience sees a black screen")}</span></div>` : slideFrame(i)}
            <div class="pv-nav"><button class="pv-btn" data-a="prev" ${i === 0 ? "disabled" : ""}>${ic("chevron-left", "icon icon-sm")}<span>${tr("Previous")}</span></button><button class="pv-btn pv-primary" data-a="next" ${i === n - 1 ? "disabled" : ""}><span>${tr("Next")}</span>${ic("chevron-right", "icon icon-sm")}</button></div></div>
          <aside class="pv-side">
            <div class="pv-label">${tr("Next slide")}</div>
            ${i < n - 1 ? `<div class="pv-next">${slideFrame(i + 1)}<span class="pv-next-title" dir="auto">${esc(ED.deck.slides[i + 1].title)}</span></div>` : `<div class="pv-end">${tr("This is the last slide")}</div>`}
            <div class="pv-label pv-notes-head"><span>${tr("Speaker notes")}</span><span class="pv-size"><button data-a="smaller" aria-label="${tr("Smaller text")}">${ic("a-arrow-down", "icon icon-sm")}</button><button data-a="bigger" aria-label="${tr("Bigger text")}">${ic("a-arrow-up", "icon icon-sm")}</button></span></div>
            <div class="pv-notes" dir="auto" style="font-size:${PRES.notesPt}px" data-no-i18n>${s.notes ? esc(s.notes).replace(/\n/g, "<br>") : `<span class="pv-empty">${tr("No notes on this slide.")}</span>`}</div>
          </aside>
        </div>`;
    }
    send();
    if (ov.isConnected && !ov.contains(document.activeElement)) ov.focus({ preventScroll: true });
  }
  const go = (k) => { const j = Math.max(0, Math.min(n - 1, k)); if (j !== i) { i = j; blank = false; render(); } };
  const close = () => { clearInterval(tick); chan && (chan.postMessage({ type: "end" }), chan.close()); if (audience && !audience.closed) audience.close(); ov.remove(); document.fullscreenElement && document.exitFullscreen().catch(() => {}); select(i); };
  function act(a) {
    if (a === "close") return close();
    if (a === "prev") return go(i - 1);
    if (a === "next") return go(i + 1);
    if (a === "presenter") { mode = "presenter"; return render(); }
    if (a === "slides") { mode = "slides"; render(); return ov.requestFullscreen?.().catch(() => {}); }
    if (a === "blank") { blank = !blank; return render(); }
    if (a === "pause") { if (pausedAt) { paused += Date.now() - pausedAt; pausedAt = 0; } else pausedAt = Date.now(); return render(); }
    if (a === "reset") { started = Date.now(); paused = 0; pausedAt = pausedAt ? Date.now() : 0; return render(); }
    if (a === "bigger" || a === "smaller") { PRES.notesPt = Math.max(14, Math.min(40, PRES.notesPt + (a === "bigger" ? 2 : -2))); localStorage.setItem("rs-notes-pt", PRES.notesPt); const el = $(".pv-notes", ov); if (el) el.style.fontSize = PRES.notesPt + "px"; return; }
    if (a === "audience") {
      if (audience && !audience.closed) { audience.focus(); return; }
      audience = window.open(`/present.html?d=${encodeURIComponent(ED.deck.id)}`, "rs-audience-" + ED.deck.id, "popup,width=1280,height=720");
      if (!audience) return toast("Your browser blocked the new window. Allow pop-ups for this site and try again.", "err");
      setTimeout(send, 600); setTimeout(render, 700);
    }
  }
  ov.addEventListener("click", (e) => { const a = e.target.closest("[data-a]")?.dataset.a; if (a) act(a); else if (mode === "slides") go(i + 1); });
  ov.addEventListener("keydown", (e) => {
    const k = e.key;
    if (k === "Escape") { if (mode === "slides" && presenter) { mode = "presenter"; return render(); } return close(); }
    if (["ArrowRight", "ArrowDown", " ", "PageDown", "Enter"].includes(k)) { e.preventDefault(); go(i + 1); }
    else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(k)) { e.preventDefault(); go(i - 1); }
    else if (k === "Home") go(0); else if (k === "End") go(n - 1);
    else if (k === "p" || k === "P") act(mode === "presenter" ? "slides" : "presenter");
    else if (k === "b" || k === "B" || k === ".") act("blank");
  });
  if (chan) chan.onmessage = (e) => { const m = e.data || {}; if (m.type === "hello") send(); else if (m.type === "next") go(i + 1); else if (m.type === "prev") go(i - 1); };
  tick = setInterval(() => { const t = $("#pvTime", ov), c = $("#pvClock", ov); if (t) t.textContent = elapsed(); if (c) c.textContent = clock(); if (mode === "presenter" && audience && audience.closed) { audience = null; render(); } }, 1000);
  document.body.append(ov); render(); ov.focus();
  if (!presenter) ov.requestFullscreen?.().catch(() => {});
}

/* fallback slide drawing (used only when the server can't draw real slide images) */
function slideHTML(s, i) {
  const t = themeOf(ED.deck.theme) || THEMES[0], rtl = ED.deck.language === "ur", c = (k) => "#" + t[k];
  const pic = s.video && s.video.poster ? s.video.poster : s.image && s.image.path ? s.image.path : "";
  const img = pic ? `/api/decks/${ED.deck.id}/images/${encodeURIComponent(pic)}` : "";
  const tc = t.dark ? c("text") : c("primary"), list = (a) => `<ul>${(a || []).map((b) => `<li>${esc(b)}</li>`).join("")}</ul>`, L = s.layout;
  const head = `<div class="t" style="color:${tc}">${esc(s.title)}</div>`;
  let body;
  if (L === "title" || L === "closing") body = `${img && L === "title" ? `<div class="img" style="${rtl ? "left" : "right"}:0;background-image:url('${img}')"></div>` : ""}<div class="big" style="color:${tc}">${esc(s.title)}</div><div class="sub">${esc(s.subtitle)}</div>`;
  else if (L === "section") body = `<div class="big" style="color:#fff">${esc(s.title)}</div><div class="sub" style="color:#fff">${esc(s.subtitle)}</div>`;
  else if ((L === "bullets_image" || L === "image_full") && img) body = head + `<div style="width:52%">${list(s.bullets)}</div><div class="img" style="${rtl ? "left" : "right"}:0;background-image:url('${img}')">${s.video ? `<span class="play">${ic("play", "icon")}</span>` : ""}</div>`;
  else if (ITEM_LAYOUTS.includes(L) && s.items.length) body = head + `<div class="cards" style="grid-template-columns:repeat(${Math.min(s.items.length, 3)},1fr)">${s.items.map((it) => `<div class="cardx" style="background:${c("surface")}">${it.value ? `<div class="val" style="color:${c("accent")}">${esc(it.value)}</div>` : ""}<b style="color:${tc}">${esc(it.title)}</b>${esc(it.text)}</div>`).join("")}</div>`;
  else body = head + list(s.bullets.length ? s.bullets : s.items.map((x) => x.title).concat(s.left_bullets, s.right_bullets));
  return `<div class="s" dir="${rtl ? "rtl" : "ltr"}" style="background:${L === "section" ? (t.dark ? c("accent") : c("primary")) : t.bg2 && t.bg_style === "gradient" ? `linear-gradient(125deg,${c("bg")},#${t.bg2})` : c("bg")};color:${c("text")}">${body}</div>`;
}

/* ---------------- decks ---------------- */
async function loadDecks() {
  const grid = $("#deckGrid");
  grid.innerHTML = Array.from({ length: 3 }, () => `<div class="deck-card"><div class="cover skeleton"></div><div class="meta"><div class="skeleton" style="height:14px;width:70%;border-radius:6px"></div></div></div>`).join("");
  let list = [];
  try { list = await api("/api/decks"); } catch (e) { toast(e.message, "err"); }
  $("#decksSub").textContent = list.length ? `${list.length} deck${list.length > 1 ? "s" : ""}${ME && ME.guest ? " · Log in or create an account to keep them safe" : ""}` : "";
  if (!list.length) {
    grid.innerHTML = `<div class="empty" style="grid-column:1/-1"><div class="em-icon">${ic("presentation", "icon icon-lg")}</div><h3>No decks yet</h3><p>Describe a topic or upload a file, and your first deck is ready in about a minute.</p><button class="btn btn-primary" data-go="create">${ic("sparkles", "icon icon-sm")}Make your first deck</button></div>`;
    return;
  }
  grid.innerHTML = "";
  list.forEach((d) => {
    const el = document.createElement("div"); el.className = "deck-card"; el.tabIndex = 0; el.setAttribute("role", "link");
    const ready = d.status === "ready";
    el.innerHTML = `<div class="cover">${ready ? `<img alt="" loading="lazy" src="/api/decks/${d.id}/preview/1.png?v=${d.updated_at}">` : `<div class="skeleton" style="height:100%"></div>`}</div>
      <div class="meta"><h3 dir="auto">${esc(d.title)}</h3><div class="row"><span class="xs subtle">${tr("{n} slides", { n: d.slides })} · ${new Date(d.updated_at * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short" })}</span>
      <span style="display:flex;gap:6px;align-items:center"><span class="badge">${esc(LANG_NAMES[d.language] || d.language)}</span><button class="btn btn-ghost btn-icon btn-sm" data-del aria-label="Delete deck">${ic("trash", "icon icon-sm")}</button></span></div></div>`;
    const img = $("img", el); if (img) img.onerror = () => { img.replaceWith(Object.assign(document.createElement("div"), { className: "skeleton", style: "height:100%;animation:none" })); };
    const open = () => ready ? (location.hash = "#/deck/" + d.id) : toast("This deck is still being made.");
    el.addEventListener("click", async (e) => {
      if (e.target.closest("[data-del]")) { e.stopPropagation(); if (!confirm(`Delete "${d.title}"? This can't be undone.`)) return; await api("/api/decks/" + d.id, { method: "DELETE" }); toast("Deck deleted."); return loadDecks(); }
      open();
    });
    el.addEventListener("keydown", (e) => e.key === "Enter" && open());
    grid.append(el);
  });
}

/* ---------------- pricing ---------------- */
async function loadPricing() {
  BILLING = BILLING || (await api("/api/billing/config"));
  const feat = (p) => [tr("{n} decks a month", { n: p.decks_per_month }), tr("Up to {n} slides per deck", { n: p.max_slides }), tr("Upload files up to {n} MB ({m} pages)", { n: p.max_upload_mb, m: p.max_source_pages }), "PowerPoint and PDF downloads", p.watermark ? "Small “Made with Radixyn” line on slides" : "No Radixyn line on slides", p.brand_kit ? "Your logo and brand colours" : null, p.api_access ? "API access" : null, p.name !== "free" ? "Works in every Radixyn tool" : null].filter(Boolean);
  const blurb = { free: "Try it and make a few decks every month.", pro: "For students, teachers and freelancers who present often.", max: "For agencies and teams making decks every day." };
  $("#plans").innerHTML = Object.values(BILLING.plans).map((p) => {
    const mine = ME && ME.limits.name === p.name;
    const cta = mine ? `<button class="btn btn-secondary" disabled>${ic("check", "icon icon-sm")}Your plan</button>` : p.name === "free" ? `<button class="btn btn-secondary" data-go="create">Start free</button>` : `<button class="btn ${p.name === "pro" ? "btn-primary" : "btn-secondary"}" data-buy="${p.name}">${tr("Upgrade to {n}", { n: tr(p.name[0].toUpperCase() + p.name.slice(1)) })}</button>`;
    return `<div class="card plan ${p.name === "pro" ? "hot" : ""}">${p.name === "pro" ? `<span class="badge badge-brand ribbon">Most popular</span>` : ""}
      <div><h3>${p.name[0].toUpperCase() + p.name.slice(1)}</h3><p class="small muted" style="margin-top:4px">${blurb[p.name] || ""}</p></div>
      <div class="price"><b>$${p.price_usd}</b><span class="muted small">/ month</span></div>${cta}
      <ul class="feats">${feat(p).map((f) => `<li>${ic("check", "icon icon-sm")}<span>${esc(f)}</span></li>`).join("")}</ul></div>`;
  }).join("");
  $$("[data-buy]").forEach((b) => (b.onclick = () => buy(b.dataset.buy)));
}
function loadScript(src) { return new Promise((ok, no) => { const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); }); }
async function buy(plan) {
  if (!ME || ME.guest) return openAuth("signup", "Create your account first, so the plan is saved to it.");
  const pd = BILLING.paddle, price = pd.prices[plan];
  if (pd.client_token && price) {
    await loadScript("https://cdn.paddle.com/paddle/v2/paddle.js");
    if (pd.environment === "sandbox") window.Paddle.Environment.set("sandbox");
    window.Paddle.Initialize({ token: pd.client_token, eventCallback: (ev) => { if (ev.name === "checkout.completed") { toast("Thank you! Your plan turns on in a few seconds."); setTimeout(loadMe, 5000); } } });
    window.Paddle.Checkout.open({ items: [{ priceId: price, quantity: 1 }], customer: { email: ME.email }, customData: { user_id: String(ME.uid), email: ME.email } });
  } else if (BILLING.gumroad[plan + "_url"]) { toast("Use the same email as your Radixyn account on Gumroad."); window.open(BILLING.gumroad[plan + "_url"], "_blank", "noopener"); }
  else toast("Payments aren't set up on this server yet.", "err");
}

/* ---------------- account ---------------- */
async function loadAccount() {
  await loadMe();
  if (ME.guest) { $("#accSub").textContent = "You're trying Radixyn Slides without an account."; openAuth("signup", "Create a free account to keep your decks and see your usage."); }
  else $("#accSub").textContent = `${ME.email} · ${ME.limits.name[0].toUpperCase() + ME.limits.name.slice(1)} plan${ME.plan_until ? " · renews or ends " + new Date(ME.plan_until * 1000).toLocaleDateString() : ""}`;
  const L = ME.limits, used = ME.usage.decks || 0;
  $("#usageBox").innerHTML = `<div class="usage-row"><span>${tr("Decks")}</span><b>${LANG.cur === "ur" ? `${L.decks_per_month} میں سے ${used}` : `${used} of ${L.decks_per_month}`}</b></div><div class="usage-bar"><i style="width:${Math.min(100, (used / L.decks_per_month) * 100)}%"></i></div>
    <p class="small muted" style="margin-top:16px">${LANG.cur === "ur" ? `ہر پریزنٹیشن میں ${L.max_slides} سلائیڈز تک · ${L.max_upload_mb} MB تک کی فائلیں۔ آپ کی گنتی ہر مہینے کی پہلی تاریخ کو دوبارہ شروع ہوتی ہے۔` : `Up to ${L.max_slides} slides per deck · files up to ${L.max_upload_mb} MB. Your count starts again on the 1st of each month.`}</p>`;
  $("#keysCard").classList.toggle("hidden", !L.api_access); $("#brandCard").style.opacity = L.brand_kit ? 1 : 0.6;
  if (ME.brand) { if (ME.brand.primary) $("#bPrimary").value = ME.brand.primary; if (ME.brand.accent) $("#bAccent").value = ME.brand.accent; }
  paintLogo(ME.brand && ME.brand.logo_path ? "/api/brand/logo?v=" + Date.now() : "");
  paintHex(); if (L.api_access) loadKeys();
}
function paintHex() { $("#bPrimaryHex").textContent = $("#bPrimary").value.toUpperCase(); $("#bAccentHex").textContent = $("#bAccent").value.toUpperCase(); }
$("#bPrimary").oninput = paintHex; $("#bAccent").oninput = paintHex;
function paintLogo(url) {
  $("#bLogoImg").classList.toggle("hidden", !url); $("#bLogoEmpty").classList.toggle("hidden", !!url); $("#bLogoDel").classList.toggle("hidden", !url);
  if (url) $("#bLogoImg").src = url; else $("#bLogoImg").removeAttribute("src");
}
$("#bLogoUp").onclick = () => $("#bLogoFile").click();
$("#bLogoFile").onchange = async () => {
  const f = $("#bLogoFile").files[0]; $("#bLogoFile").value = ""; if (!f) return;
  const fd = new FormData(); fd.append("file", f);
  const t = toast("Adding your logo…", "busy", 30000);
  try { const r = await api("/api/brand/logo", { method: "POST", form: fd }); ME.brand = r; paintLogo(r.logo_url); toast("Logo saved. New decks will show it."); }
  catch (e) { toast(e.message, "err"); if (e.status === 403) go("pricing"); } finally { t.remove(); }
};
$("#bLogoDel").onclick = async () => { try { ME.brand = await api("/api/brand/logo", { method: "DELETE" }); paintLogo(""); toast("Logo removed."); } catch (e) { toast(e.message, "err"); } };
$("#bSave").onclick = async () => { try { await api("/api/brand", { method: "PUT", json: { primary: $("#bPrimary").value, accent: $("#bAccent").value } }); toast("Brand colours saved. New decks will use them."); } catch (e) { toast(e.message, "err"); if (e.status === 403) go("pricing"); } };
async function loadKeys() {
  const keys = await api("/api/keys");
  $("#keyList").innerHTML = keys.length ? keys.map((k) => `<div class="key-row">${ic("key-round", "icon icon-sm")}<span class="mono">${esc(k.prefix)}…</span><span class="small muted" style="flex:1">${esc(k.name || "Untitled")} · made ${new Date(k.created * 1000).toLocaleDateString()}</span><button class="btn btn-danger btn-sm" data-key="${k.id}">Delete</button></div>`).join("") : `<p class="small subtle">No keys yet.</p>`;
  $$("[data-key]").forEach((b) => (b.onclick = async () => { if (!confirm("Delete this key? Apps using it stop working.")) return; await api("/api/keys/" + b.dataset.key, { method: "DELETE" }); loadKeys(); }));
}
$("#keyNew").onclick = async () => {
  try {
    const r = await api("/api/keys", { method: "POST", json: { name: $("#keyName").value } }); $("#keyName").value = "";
    $("#keyShow").innerHTML = `<div class="secret" style="margin-top:12px"><span class="mono" style="flex:1">${esc(r.key)}</span><button class="btn btn-secondary btn-sm" id="copyKey">${ic("copy", "icon icon-sm")}Copy</button></div><p class="hint" style="margin-top:6px">Copy it now. For safety it isn't shown again.</p>`;
    $("#copyKey").onclick = () => navigator.clipboard.writeText(r.key).then(() => toast("Key copied."));
    loadKeys();
  } catch (e) { toast(e.message, "err"); }
};

/* ---------------- start ---------------- */
(async () => {
  api("/api/health").then((h) => {
    const on = h.videos && h.videos !== "none";
    $("#vidGroup").classList.toggle("hidden", !on); $("#videosRow").classList.toggle("hidden", !on);
  }).catch(() => {});
  try { THEMES = await api("/api/themes"); renderThemes(); await loadMe(); TEMPLATES = await api("/api/templates").catch(() => []); renderTemplates(); }
  catch (e) { toast("Can't reach the server: " + e.message, "err", 9000); }
  route();
})();
