/* Theme gallery: 1,000+ ready themes, search, "describe it", build your own, saved themes.
   Loaded after app.js and uses its helpers ($, esc, ic, api, toast, tr, THEMES). */
"use strict";

const THEME_CACHE = {};             // key -> theme info, for themes outside the featured list
const FONT_STACK = {
  "Calibri": "Calibri, Carlito, 'Segoe UI', sans-serif", "Cambria": "Cambria, Caladea, Georgia, serif",
  "Georgia": "Georgia, 'DejaVu Serif', serif", "Arial": "Arial, 'Liberation Sans', Helvetica, sans-serif",
  "Century Gothic": "'Century Gothic', 'Avenir Next', Futura, 'URW Gothic', sans-serif",
  "Trebuchet MS": "'Trebuchet MS', 'Segoe UI', sans-serif", "Constantia": "Constantia, Georgia, serif",
  "Corbel": "Corbel, 'Segoe UI', sans-serif", "Candara": "Candara, 'Segoe UI', sans-serif",
  "Franklin Gothic Medium": "'Franklin Gothic Medium', 'Arial Narrow', Arial, sans-serif",
  "Verdana": "Verdana, 'DejaVu Sans', sans-serif", "Rockwell": "Rockwell, 'Roboto Slab', Georgia, serif",
  "Aptos Display": "'Aptos Display', Aptos, 'Segoe UI', Inter, sans-serif", "Aptos": "Aptos, 'Segoe UI', Inter, sans-serif",
};
const fontCss = (f) => FONT_STACK[f] || `'${f}', sans-serif`;
const FAMILIES = [["blue", "#2563EB"], ["teal", "#0F9488"], ["green", "#16A34A"], ["yellow", "#CA8A04"], ["orange", "#EA580C"],
  ["red", "#DC2626"], ["pink", "#DB2777"], ["purple", "#7C3AED"], ["brown", "#7C5A43"], ["neutral", "#4B5563"]];

function themeOf(key) {
  return THEMES.find((t) => t.key === key) || THEME_CACHE[key] || null;
}
async function ensureTheme(key) {
  if (themeOf(key)) return themeOf(key);
  try { THEME_CACHE[key] = await api(`/api/themes/info?key=${encodeURIComponent(key)}`); } catch { return THEMES[0]; }
  return THEME_CACHE[key];
}
const mixHex = (a, b, t) => {
  const p = (h) => [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  const x = p(a), y = p(b);
  return x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("");
};

/* A small slide drawn in CSS: title, accent shapes in the theme's style, and three cards. */
function miniSlide(t, title = "Your big idea", opts = {}) {
  // designed templates have real rendered covers: show those, not a drawing
  if (t.preview || (typeof THEMES !== "undefined" && THEMES.some((x) => x.key === t.key)))
    return `<div class="mini mini-img" aria-hidden="true"><img src="/themes/${t.key}-1.jpg" alt="" loading="lazy"></div>`;
  const c = (k) => "#" + t[k], bg2 = t.bg2 ? "#" + t.bg2 : "";
  const bs = t.bg_style || t.background || "solid";
  const back = bs === "gradient" && bg2 ? `linear-gradient(125deg, ${c("bg")} 0%, ${bg2} 100%)`
    : bs === "glow" && bg2 ? `radial-gradient(circle at 92% 0%, ${bg2} 0 38%, transparent 39%), radial-gradient(circle at 0% 100%, ${bg2}99 0 26%, transparent 27%), ${c("bg")}`
      : c("bg");
  const tc = t.dark ? c("text") : c("primary");
  const deco = {
    bar: `<i style="left:0;top:0;bottom:0;width:2.2%;background:${c("primary")}"></i>`,
    band: `<i style="left:0;right:0;top:0;height:3.4%;background:${c("primary")}"></i><i style="left:0;top:3.4%;width:35%;height:1.4%;background:${c("accent")}"></i>`,
    corner: `<i style="right:-9%;top:-30%;width:28%;aspect-ratio:1;border-radius:50%;background:${c("accent")};opacity:.2"></i>`,
    frame: `<i style="inset:4%;border:1.5px solid ${c("accent")};background:none"></i>`,
    underline: `<i style="left:7%;top:31%;width:11%;height:1.6%;background:${c("accent")}"></i>`,
    blob: `<i style="right:-8%;top:-34%;width:30%;aspect-ratio:1;border-radius:50%;background:${c("accent")};opacity:.15"></i><i style="left:-8%;bottom:-30%;width:20%;aspect-ratio:1;border-radius:50%;background:${c("primary")};opacity:.1"></i>`,
    dots: `<i style="right:5%;top:3%;width:14%;height:6%;background:radial-gradient(${c("accent")} 32%, transparent 34%) 0 0/9% 50%"></i>`,
    edge: `<i style="right:0;top:0;bottom:0;width:2.6%;background:${c("primary")}"></i><i style="right:0;top:12%;width:2.6%;height:15%;background:${c("accent")}"></i>`,
    stripe: `<i style="left:1%;top:0;bottom:0;width:.8%;background:${c("primary")}"></i><i style="left:2.4%;top:0;bottom:0;width:.8%;background:${c("accent")}"></i><i style="left:3.8%;top:0;bottom:0;width:.8%;background:${c("accent2")}"></i>`,
    minimal: "",
  }[t.style] || "";
  const cardBg = t.cards === "outline" ? "transparent" : t.cards === "tint" ? "#" + mixHex(t.surface, t.accent, t.dark ? 0.16 : 0.08) : c("surface");
  const cardCss = `background:${cardBg};${t.cards === "outline" ? `border:1px solid #${mixHex(t.primary, t.bg, 0.55)};` : ""}${t.cards === "shadow" ? "box-shadow:0 3px 8px rgb(0 0 0/.18);" : ""}`;
  const dots = ["accent", "accent2", "primary"];
  return `<div class="mini" style="background:${back};color:${c("text")}" aria-hidden="true">${deco}
    <div class="mini-t" style="color:${tc};font-family:${fontCss(t.heading_font)}">${esc(title)}</div>
    <div class="mini-cards">${dots.map((d) => `<div style="${cardCss}"><span style="background:${c(d)}"></span><b style="background:${c("text")}"></b><b style="background:${c("muted")};width:70%"></b></div>`).join("")}</div>
    ${opts.badge ? `<span class="mini-badge">${opts.badge}</span>` : ""}</div>`;
}

/* ---------------- dialog ---------------- */
const GAL = { pick: null, onPick: null, offset: 0, total: 0, q: "", mode: "", family: "", style: "", font: "", opts: null, custom: null, tab: "gallery", kind: "templates" };
const favs = () => { try { return JSON.parse(localStorage.getItem("rs-fav-themes") || "[]"); } catch { return []; } };
const setFavs = (a) => localStorage.setItem("rs-fav-themes", JSON.stringify(a.slice(0, 60)));

function tile(t) {
  THEME_CACHE[t.key] = THEME_CACHE[t.key] || t;
  const fav = favs().some((f) => f.key === t.key);
  const b = document.createElement("div");
  b.className = "gal-tile"; b.setAttribute("role", "option"); b.tabIndex = 0; b.dataset.key = t.key;
  b.setAttribute("aria-selected", String(GAL.pick && GAL.pick.key === t.key));
  b.innerHTML = `${miniSlide(t)}<div class="gal-meta"><span class="gal-name" title="${esc(t.name)}">${esc(t.name)}</span>
    <button class="gal-fav" type="button" aria-pressed="${fav}" aria-label="${fav ? tr("Remove from saved") : tr("Save theme")}">${ic("heart", "icon icon-sm")}</button></div>`;
  b.onclick = (e) => {
    if (e.target.closest(".gal-fav")) { toggleFav(t, e.target.closest(".gal-fav")); return; }
    select(t);
  };
  b.ondblclick = () => { select(t); useTheme(); };
  b.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(t); } };
  return b;
}
function toggleFav(t, btn) {
  let a = favs();
  const on = a.some((f) => f.key === t.key);
  a = on ? a.filter((f) => f.key !== t.key) : [t, ...a];
  setFavs(a); btn.setAttribute("aria-pressed", String(!on));
  toast(on ? tr("Removed from saved themes") : tr("Saved. Find it under Saved."));
}
function select(t) {
  GAL.pick = t; THEME_CACHE[t.key] = t;
  document.querySelectorAll("#galDlg .gal-tile").forEach((x) => x.setAttribute("aria-selected", String(x.dataset.key === t.key)));
  $("#galPickName").textContent = t.name; $("#galUse").disabled = false;
  $("#galPickPrev").innerHTML = miniSlide(t, "Aa");
}
function useTheme() {
  if (!GAL.pick) return;
  const t = GAL.pick;
  const recent = JSON.parse(localStorage.getItem("rs-recent-themes") || "[]").filter((x) => x.key !== t.key);
  localStorage.setItem("rs-recent-themes", JSON.stringify([t, ...recent].slice(0, 12)));
  $("#galDlg").close();
  GAL.onPick && GAL.onPick(t);
}

async function loadGallery(reset = true) {
  if (reset) { GAL.offset = 0; $("#galGrid").innerHTML = Array.from({ length: 12 }, () => `<div class="gal-tile"><div class="mini skeleton"></div></div>`).join(""); }
  const p = new URLSearchParams({ q: GAL.q, mode: GAL.mode, family: GAL.family, style: GAL.style, font: GAL.font, offset: GAL.offset, limit: 48, kind: GAL.kind });
  let r;
  try { r = await api(`/api/themes/gallery?${p}`); } catch (e) { toast(e.message, "err"); return; }
  if (reset) $("#galGrid").innerHTML = "";
  let group = "";
  r.items.forEach((t) => {
    if (GAL.kind === "templates" && t.group !== group) {     // headings between art and clean templates
      group = t.group;
      const h = document.createElement("div"); h.className = "gal-group";
      h.innerHTML = `<b>${esc(tr(group === "art" ? "Art templates" : "Clean templates"))}</b><span class="xs subtle">${esc(tr(group === "art" ? "Drawn artwork on every slide: spheres, light trails, waves, glass, grids" : "Calm, type-led designs for reports and business"))}</span>`;
      $("#galGrid").append(h);
    }
    $("#galGrid").append(tile(t));
  });
  GAL.offset += r.items.length; GAL.total = r.total;
  $("#galCount").textContent = GAL.kind === "templates" ? tr("{n} templates", { n: r.total }) : tr("{n} colour styles", { n: r.total.toLocaleString() });
  if (GAL.kind === "templates") $("#galSub").textContent = tr("Designed templates. Each one has its own cover, agenda, section and photo slides.");
  else if (!GAL.q && !GAL.mode && !GAL.family && !GAL.style && !GAL.font && GAL.combos)
    $("#galSub").textContent = tr("{a} colour styles for simple decks, or build your own from {b} combinations.", { a: r.total.toLocaleString(), b: GAL.combos.toLocaleString() });
  $("#galMore").classList.toggle("hidden", GAL.offset >= r.total);
  if (!r.total) $("#galGrid").innerHTML = `<p class="muted small" style="grid-column:1/-1;padding:24px 0">${tr("Nothing matches. Try fewer filters or other words.")}</p>`;
}

function galTab(name) {
  GAL.tab = name;
  const panel = name === "colors" ? "gallery" : name;
  document.querySelectorAll("#galDlg [data-gtab]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.gtab === name)));
  document.querySelectorAll("#galDlg [data-gpanel]").forEach((p) => p.classList.toggle("hidden", p.dataset.gpanel !== panel));
  if (panel === "gallery") {
    const kind = name === "colors" ? "colors" : "templates";
    // colour, style and font filters only apply to colour styles
    ["#galFam", "#galStyle", "#galFont"].forEach((id) => $(id).classList.toggle("hidden", kind === "templates"));
    $("#galQ").placeholder = tr(kind === "templates" ? "Search: neon, glass, waves, corporate, dark…" : "Search: ocean, luxury, dark, school, سبز…");
    if (kind !== GAL.kind || !$("#galGrid").children.length) { GAL.kind = kind; loadGallery(); }
  }
  if (name === "saved") paintSaved();
  if (name === "build") paintBuild();
}
function paintSaved() {
  const grid = $("#galSaved"); grid.innerHTML = "";
  const isTpl = (t) => THEMES.some((x) => x.key === t.key);      // old colour themes are no longer offered
  const f = favs().filter(isTpl), rec = JSON.parse(localStorage.getItem("rs-recent-themes") || "[]").filter(isTpl);
  const sec = (label, list) => {
    if (!list.length) return;
    const h = document.createElement("h3"); h.className = "section-title"; h.style.gridColumn = "1/-1"; h.textContent = tr(label); grid.append(h);
    list.forEach((t) => grid.append(tile(t)));
  };
  sec("Saved", f); sec("Used lately", rec);
  if (!f.length && !rec.length) grid.innerHTML = `<p class="muted small" style="grid-column:1/-1;padding:24px 0">${tr("Tap the heart on any template to keep it here.")}</p>`;
}

async function describe() {
  const q = $("#galDescQ").value.trim(); if (!q) return $("#galDescQ").focus();
  const r = await api(`/api/themes/gallery?${new URLSearchParams({ q, limit: 24 })}`).catch((e) => toast(e.message, "err"));
  const g = $("#galDescGrid"); g.innerHTML = "";
  (r ? r.items : []).forEach((t) => g.append(tile(t)));
  if (r && r.items[0]) select(r.items[0]);
}

/* build your own */
async function paintBuild() {
  if (!GAL.opts) {
    GAL.opts = await api("/api/themes/options");
    $("#bFont").innerHTML = GAL.opts.fonts.map((f) => `<option value="${f.key}">${esc(f.name)} · ${esc(f.heading)}</option>`).join("");
    $("#bStyle").innerHTML = GAL.opts.styles.map((s) => `<option value="${s.key}">${esc(tr(s.name))}</option>`).join("");
    $("#bPalettes").innerHTML = GAL.opts.palettes.map((p) => `<button type="button" class="sw3" title="${esc(p.name)}" data-c="${p.colors.join(",")}">${p.colors.map((c) => `<i style="background:#${c}"></i>`).join("")}</button>`).join("");
    $("#bPalettes").onclick = (e) => { const b = e.target.closest(".sw3"); if (!b) return; const [p, a] = b.dataset.c.split(","); $("#bPrimary").value = "#" + p; $("#bAccent").value = "#" + a; buildPreview(); };
    $("#bFont").value = "modern"; $("#bStyle").value = "blob";
  }
  buildPreview();
}
let buildTimer = 0;
function buildPreview() {
  clearTimeout(buildTimer);
  buildTimer = setTimeout(async () => {
    const body = { primary: $("#bPrimary").value, accent: $("#bAccent").value, dark: $("#bMode").dataset.value === "dark",
      font: $("#bFont").value, style: $("#bStyle").value, background: $("#bBg").dataset.value, cards: $("#bCards").dataset.value };
    try {
      const t = await api("/api/themes/custom", { method: "POST", json: body });
      t.name = tr("My theme");
      GAL.custom = t; $("#bPrev").innerHTML = miniSlide(t, $("#bTitle").value || "Your big idea"); select(t);
    } catch (e) { toast(e.message, "err"); }
  }, 120);
}
async function fromLogo(file) {
  const fd = new FormData(); fd.append("file", file);
  try {
    const t = await api(`/api/themes/from-image?dark=${$("#bMode").dataset.value === "dark"}`, { method: "POST", form: fd });
    $("#bPrimary").value = "#" + t.picked[0]; if (t.picked[1]) $("#bAccent").value = "#" + t.picked[1];
    buildPreview(); toast(tr("Colours taken from your picture."));
  } catch (e) { toast(e.message, "err"); }
}
function segInit(id, onChange) {
  const el = $(id);
  el.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    el.dataset.value = b.dataset.v; onChange && onChange(b.dataset.v);
  });
}

function openGallery(currentKey, onPick) {
  GAL.onPick = onPick; GAL.pick = themeOf(currentKey);
  $("#galPickName").textContent = GAL.pick ? GAL.pick.name : tr("Pick a template"); $("#galUse").disabled = !GAL.pick;
  $("#galPickPrev").innerHTML = GAL.pick ? miniSlide(GAL.pick, "Aa") : "";
  if (GAL.tab !== "saved") GAL.tab = "gallery";      // only designed templates are offered now
  $("#galDlg").showModal(); galTab(GAL.tab);
  setTimeout(() => $("#galQ").focus(), 50);
}

function initGallery() {
  $("#galFam").innerHTML = `<button type="button" class="fam" aria-pressed="true" data-f="" aria-label="${tr("All colours")}"><span class="fam-all"></span></button>` +
    FAMILIES.map(([f, c]) => `<button type="button" class="fam" aria-pressed="false" data-f="${f}" title="${tr(f)}" aria-label="${tr(f)}"><span style="background:${c}"></span></button>`).join("");
  $("#galFam").onclick = (e) => {
    const b = e.target.closest(".fam"); if (!b) return;
    $("#galFam").querySelectorAll(".fam").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    GAL.family = b.dataset.f; loadGallery();
  };
  segInit("#galMode", (v) => { GAL.mode = v; loadGallery(); });
  let qt = 0;
  $("#galQ").addEventListener("input", () => { clearTimeout(qt); qt = setTimeout(() => { GAL.q = $("#galQ").value.trim(); loadGallery(); }, 250); });
  $("#galStyle").onchange = () => { GAL.style = $("#galStyle").value; loadGallery(); };
  $("#galFont").onchange = () => { GAL.font = $("#galFont").value; loadGallery(); };
  $("#galMore").onclick = () => loadGallery(false);
  $("#galClose").onclick = () => $("#galDlg").close();
  $("#galUse").onclick = useTheme;
  document.querySelectorAll("#galDlg [data-gtab]").forEach((b) => (b.onclick = () => galTab(b.dataset.gtab)));
  $("#galDescGo").onclick = describe;
  $("#galDescQ").addEventListener("keydown", (e) => e.key === "Enter" && describe());
  document.querySelectorAll("#galDlg .desc-chip").forEach((b) => (b.onclick = () => { $("#galDescQ").value = b.textContent; describe(); }));
  ["#bPrimary", "#bAccent", "#bFont", "#bStyle"].forEach((id) => $(id).addEventListener("input", buildPreview));
  $("#bTitle").addEventListener("input", buildPreview);
  ["#bMode", "#bBg", "#bCards"].forEach((id) => segInit(id, buildPreview));
  $("#bLogoBtn").onclick = () => $("#bLogo").click();
  $("#bLogo").onchange = (e) => { e.target.files[0] && fromLogo(e.target.files[0]); e.target.value = ""; };
  api("/api/themes/options").then((o) => {
    GAL.opts = null;
    $("#galStyle").innerHTML = `<option value="">${tr("Any style")}</option>` + o.styles.map((s) => `<option value="${s.key}">${esc(tr(s.name))}</option>`).join("");
    $("#galFont").innerHTML = `<option value="">${tr("Any font")}</option>` + o.fonts.map((f) => `<option value="${f.key}">${esc(f.name)}</option>`).join("");
    GAL.combos = o.combinations;
  }).catch(() => {});
}
initGallery();
