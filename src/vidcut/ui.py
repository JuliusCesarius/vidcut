"""The chapter page, styled with the DashOne Design System.

One template, two modes:
- static: preview.html written by `vidcut analyze`. Read-only; plays chapters
  from the video next to the _vidcut folder.
- serve: the editor served by `vidcut serve`. Saves edits and renders.

Tokens and rules come from the DashOne Design System:
https://claude.ai/artifact/5vVd2f4uhSKt4Nh9Ancpkp
"""
import json
from html import escape
from pathlib import Path
from urllib.parse import quote

CSS = r"""
/* DashOne Design System (Luminous Blue primary, Glasswork foundations, Enlace anatomy).
   Source of truth: https://claude.ai/artifact/5vVd2f4uhSKt4Nh9Ancpkp (project/tokens.json).
   Token names below match that system; values are its light and dark themes. */
:root{
  --canvas:#f9f8f8; --card:#ffffff; --warm:#ededee;
  --void:#121c31; --ink:#202124; --pine:#4b4c50; --ash:#68696d;
  --line:#dcdcdf; --line-soft:rgba(18,28,49,.07); --line-strong:#8a8b8f; --scrim:rgba(10,10,10,.4);
  --blue:#116ef0; --blue-deep:#0b4fb5; --blue-ice:#e7f0fe; --blue-ice-hover:#d6e5fd;
  --blue-ghost:#bbd5fb; --blue-on-dark:#9fc2f7; --grape-glow:#0b4fb5; --grape-ice:#e7f0fe;
  --midnight:#0b1b33; --on-brand:#ffffff; --on-brand-muted:rgba(255,255,255,.76);
  --focus-ring:#116ef0; --focus-ring-dark:#9fc2f7;
  --disabled-bg:#ededee; --disabled-fg:#7d7e82;
  --ok:#0e6b4f; --ok-bg:#d6f1e4; --warn:#7a5400; --warn-bg:#fff3c4; --err:#b02525; --err-bg:#fcebeb;
  --gw-shadow-card:0 0 0 1px #f1f5f9,0 2px 4px rgba(0,0,0,.05),0 12px 24px rgba(0,0,0,.05);
  --shadow-focus:0 0 0 3px rgba(77,107,254,.22);

  --font-heading:"Montserrat","DM Sans",system-ui,sans-serif;
  --font-body:"DM Sans",system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;
  --font-mono:"Fragment Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --step-1:4px; --step-2:8px; --step-3:12px; --step-4:16px; --step-5:24px; --step-6:32px;
  --radius-xs:4px; --radius-sm:8px; --radius-md:10px; --radius-lg:12px; --radius-xl:16px;
  --radius-2xl:24px; --radius-pill:100px;
  --dur-micro:100ms; --dur-fast:150ms; --dur-base:200ms; --dur-slow:350ms;
  --ease-std:cubic-bezier(.4,0,.2,1); --ease-out:cubic-bezier(.19,1,.22,1);
  --hit:44px;
}
@media (prefers-color-scheme:dark){:root{
  color-scheme:dark;
  --canvas:#0a0a0a; --card:#1c1c1d; --warm:#262627;
  --void:#ffffff; --ink:#ececed; --pine:#b5b6ba; --ash:#9a9ba0;
  --line:#333336; --line-soft:rgba(255,255,255,.08); --line-strong:#6e6f74; --scrim:rgba(0,0,0,.6);
  --blue-deep:#9fc2f7; --blue-ice:#0e2246; --blue-ice-hover:#13305f; --blue-ghost:#1d3d73;
  --grape-ice:#0e2246; --focus-ring:#9fc2f7;
  --disabled-bg:#262627; --disabled-fg:#8a8b90;
  --ok:#4ade80; --ok-bg:#0f2e22; --warn:#f2c14e; --warn-bg:#3a2c06; --err:#ff8a80; --err-bg:#3b1414;
  --gw-shadow-card:inset 0 1px 0 0 rgba(255,255,255,.12);
}}
*{box-sizing:border-box}
body{margin:0;background:var(--canvas);color:var(--ink);font-family:var(--font-body);
  font-size:16px;line-height:1.6}
header{background:var(--midnight);color:var(--on-brand);padding:var(--step-6) var(--step-6) var(--step-5)}
.eyebrow{font-family:var(--font-mono);font-size:12px;line-height:1;letter-spacing:.2em;
  text-transform:uppercase;color:var(--blue-on-dark);margin:0 0 var(--step-3)}
h1{font-family:var(--font-heading);font-weight:600;font-size:28px;line-height:1.25;
  letter-spacing:-.02em;margin:0;overflow-wrap:anywhere}
header p.stats{margin:var(--step-2) 0 0;color:var(--on-brand-muted);font-size:14px}
main{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:var(--step-6);
  padding:var(--step-6);align-items:start}
@media (max-width:1100px){main{grid-template-columns:1fr}}
@media (max-width:767px){main{padding:var(--step-5)}header{padding:var(--step-5)}}
.side{display:flex;flex-direction:column;gap:var(--step-6);position:sticky;top:var(--step-6)}
@media (max-width:1100px){.side{position:static}}
.card{background:var(--card);border-radius:var(--radius-2xl);box-shadow:var(--gw-shadow-card);
  overflow:hidden}
.card h2{font-family:var(--font-body);font-weight:500;font-size:18px;line-height:1.5;
  letter-spacing:-.01em;margin:0;padding:var(--step-5) var(--step-5) 0;color:var(--void)}
.card .body{padding:var(--step-4) var(--step-5) var(--step-5)}
.card p{margin:0 0 var(--step-3);color:var(--ink);font-size:14px}
.tablewrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:var(--step-3) var(--step-3);text-align:left;vertical-align:middle}
th{color:var(--pine);font-weight:500;font-size:12px;white-space:nowrap;
  border-bottom:1px solid var(--line-soft)}
tbody tr+tr td{box-shadow:inset 0 1px 0 var(--line-soft)}
tbody tr+tr td:first-child{box-shadow:none}
td.num{font-family:var(--font-mono);font-size:13px;text-align:right;white-space:nowrap;color:var(--void)}
th.num{text-align:right}
tr.dropped td.num{color:var(--ash);text-decoration:line-through}
tr.dropped .thumb img{opacity:.45}
tr.active td{background:var(--blue-ice)}
tr.active td:first-child{box-shadow:inset 2px 0 0 var(--blue)}
.badge{display:inline-flex;align-items:center;gap:var(--step-1);white-space:nowrap;
  padding:2px var(--step-3);border-radius:var(--radius-pill);font-size:13px;font-weight:500;
  background:var(--warm);color:var(--pine)}
.badge.high{background:var(--warn-bg);color:var(--warn)}
.keepwrap{display:flex;align-items:center;gap:var(--step-2);font-size:13px;color:var(--pine);
  white-space:nowrap}
button,input{font:inherit;color:inherit}
button:focus,input:focus{outline:none}
button:focus-visible,.switch input:focus-visible+span{outline:2px solid var(--focus-ring);outline-offset:2px}
.btn{min-height:var(--hit);padding:0 var(--step-5);border-radius:var(--radius-pill);border:0;
  font-size:15px;font-weight:500;line-height:1.2;cursor:pointer;
  transition:background var(--dur-base) var(--ease-std)}
.btn.primary{background:var(--blue);color:var(--on-brand)}
.btn.primary:hover{background:var(--grape-glow)}
.btn.soft{background:var(--grape-ice);color:var(--blue-deep)}
.btn.soft:hover{background:var(--blue-ice-hover)}
.btn:disabled,.btn:disabled:hover{background:var(--disabled-bg);color:var(--disabled-fg);cursor:not-allowed}
.btn.small{padding:0 var(--step-4);font-size:14px}
.thumb{display:block;padding:0;border:0;background:none;border-radius:var(--radius-lg);
  cursor:zoom-in;min-width:var(--hit);min-height:var(--hit)}
.thumb img{height:88px;display:block;border-radius:var(--radius-lg);
  transition:opacity var(--dur-base) var(--ease-std)}
.switch{position:relative;display:inline-flex;align-items:center;justify-content:center;
  min-width:var(--hit);min-height:var(--hit);cursor:pointer}
.switch input{position:absolute;inset:0;opacity:0;margin:0;cursor:pointer}
.switch span{width:40px;height:24px;border-radius:var(--radius-pill);background:var(--line-strong);
  position:relative;transition:background var(--dur-base) var(--ease-std)}
.switch span::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;
  border-radius:50%;background:#fff;transition:transform var(--dur-base) var(--ease-std)}
.switch input:checked+span{background:var(--blue)}
.switch input:checked+span::after{transform:translateX(16px)}
.switch input:disabled{cursor:not-allowed}
input.note,.field input[type=text],.field input[type=number]{min-height:var(--hit);
  padding:0 var(--step-3);border-radius:var(--radius-md);border:1px solid var(--line-strong);
  background:var(--card);color:var(--ink);font-size:14px;
  transition:border-color var(--dur-base) var(--ease-std),box-shadow var(--dur-base) var(--ease-std)}
input.note:focus,.field input:focus{border-color:var(--focus-ring);
  box-shadow:0 0 0 1px var(--focus-ring),var(--shadow-focus)}
input.note{width:100%;min-width:160px}
@media (max-width:767px){input.note,.field input[type=text],.field input[type=number]{font-size:16px}}
video{display:block;width:100%;max-height:60vh;background:#000;border-radius:var(--radius-lg)}
.player-label{font-family:var(--font-mono);font-size:12px;line-height:1.4;color:var(--pine);
  margin:0 0 var(--step-2)}
.field{display:grid;grid-template-columns:1fr 112px;align-items:center;gap:var(--step-3);
  margin:0 0 var(--step-3)}
.field label{color:var(--pine);font-size:14px;font-weight:500;line-height:1.3}
.field input{font-family:var(--font-mono);text-align:right;width:100%}
.check{display:flex;align-items:center;gap:var(--step-3);min-height:var(--hit);color:var(--pine);
  font-size:14px;font-weight:500;cursor:pointer}
.check input{width:20px;height:20px;margin:0;accent-color:var(--blue)}
.check input:focus-visible{outline:2px solid var(--focus-ring);outline-offset:2px}
.estimate{background:var(--blue-ice);color:var(--void);border-radius:var(--radius-xl);
  padding:var(--step-3) var(--step-4);margin:var(--step-2) 0 var(--step-4);font-size:14px;line-height:1.6}
.estimate b{font-family:var(--font-mono);font-weight:400;font-size:13px}
.note-warn{display:block;margin-top:var(--step-2);color:var(--warn)}
.error{color:var(--err)}
.row{display:flex;align-items:center;gap:var(--step-3);flex-wrap:wrap}
.status{font-size:14px;color:var(--ash);margin:0}
.bar{height:8px;border-radius:var(--radius-xs);background:var(--warm);overflow:hidden;
  margin:var(--step-4) 0 var(--step-2)}
.bar>div{height:100%;width:0;background:var(--blue);transition:width var(--dur-slow) var(--ease-std)}
pre.log{max-height:140px;overflow:auto;font-family:var(--font-mono);font-size:12px;line-height:1.7;
  background:var(--warm);color:var(--ink);border-radius:var(--radius-lg);padding:var(--step-3);
  white-space:pre-wrap}
code{font-family:var(--font-mono);font-size:13px;background:var(--warm);color:var(--ink);
  padding:2px 6px;border-radius:var(--radius-xs);overflow-wrap:anywhere}
#box{position:fixed;inset:0;background:var(--scrim);backdrop-filter:blur(12px);display:none;
  align-items:center;justify-content:center;cursor:zoom-out;z-index:2000}
#box.on{display:flex}
#box img{max-width:94vw;max-height:94vh;border-radius:var(--radius-xl)}
#close{position:fixed;top:var(--step-4);right:var(--step-4);width:var(--hit);height:var(--hit);
  border-radius:var(--radius-pill);border:0;background:var(--midnight);color:var(--on-brand);
  font-size:22px;line-height:1;cursor:pointer}
#close:focus-visible{outline-color:var(--focus-ring-dark)}
.hidden{display:none!important}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
@media (prefers-reduced-transparency:reduce){#box{backdrop-filter:none}}
"""

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500&family=Fragment+Mono&family=Montserrat:wght@600&display=swap">
<style>__CSS__</style></head><body>
<header>
  <p class="eyebrow">vidcut · chapter editor</p>
  <h1 id="title">__TITLE__</h1>
  <p class="stats" id="stats"></p>
</header>
<main>
  <section class="card" aria-labelledby="chapters-h">
    <h2 id="chapters-h">Chapters</h2>
    <div class="body tablewrap"><table>
      <thead><tr><th>Keep</th><th class="num">#</th><th class="num">Start</th><th class="num">End</th>
        <th class="num">Length</th><th>Idle</th><th>Thumbnail</th><th>Watch</th>
        <th class="serve-only">Note</th></tr></thead>
      <tbody id="rows"></tbody>
    </table></div>
  </section>
  <aside class="side">
    <section class="card" aria-labelledby="player-h">
      <h2 id="player-h">Player</h2>
      <div class="body">
        <p class="player-label" id="player-label">Pick a chapter and press Play.</p>
        <video id="player" controls preload="metadata" playsinline></video>
      </div>
    </section>
    <section class="card serve-only" aria-labelledby="render-h">
      <h2 id="render-h">Render</h2>
      <div class="body">
        <div class="field"><label for="target">Final length</label>
          <input id="target" type="text" inputmode="numeric" value="5:00"></div>
        <div class="field"><label for="pad">Seconds kept from each idle stretch</label>
          <input id="pad" type="number" min="0" max="10" step="0.5" value="0.5"></div>
        <div class="field"><label for="maxspeed">Speed-up cap</label>
          <input id="maxspeed" type="number" min="1" max="16" step="0.5" value="4"></div>
        <label class="check"><input id="keepidle" type="checkbox"> Don't cut idle stretches</label>
        <div class="estimate" id="estimate" aria-live="polite"></div>
        <div class="row">
          <button class="btn primary" id="render" type="button">Render video</button>
          <span class="status" id="save-status" aria-live="polite"></span>
        </div>
        <div id="job" class="hidden">
          <div class="bar" role="progressbar" aria-label="Render progress" aria-valuemin="0"
               aria-valuemax="100"><div id="bar"></div></div>
          <p class="status" id="job-status" aria-live="polite"></p>
          <pre class="log hidden" id="log"></pre>
        </div>
        <div id="result" class="hidden">
          <p class="player-label">Result</p>
          <video id="result-video" controls preload="metadata" playsinline></video>
          <p class="status">Saved to <code id="result-path"></code></p>
        </div>
      </div>
    </section>
    <section class="card static-only" aria-labelledby="edit-h">
      <h2 id="edit-h">Edit and render</h2>
      <div class="body">
        <p>This page is read-only. To keep or drop chapters, add notes and render from the browser, run:</p>
        <p><code id="serve-cmd"></code></p>
      </div>
    </section>
  </aside>
</main>
<div id="box" role="dialog" aria-modal="true" aria-label="Full size thumbnail">
  <button id="close" type="button" aria-label="Close">&times;</button><img alt=""></div>
<script>
const MODE = "__MODE__";
const VIDEO_SRC = "__VIDEO_SRC__";
const THUMB_BASE = "__THUMB_BASE__";
let DATA = __DATA__;
const $ = id => document.getElementById(id);

function fmt(secs) {
  secs = Math.round(secs);
  return Math.floor(secs / 60) + ":" + String(secs % 60).padStart(2, "0");
}
function parseTime(text) {
  text = String(text).trim().toLowerCase();
  if (!text) return NaN;
  if (text.endsWith("m")) return parseFloat(text) * 60;
  if (text.endsWith("s")) return parseFloat(text);
  let secs = 0;
  for (const part of text.split(":")) {
    if (!/^\d+(\.\d+)?$/.test(part)) return NaN;
    secs = secs * 60 + parseFloat(part);
  }
  return secs;
}
// Same algorithm as vidcut.cli.subtract.
function subtract(segments, spans, pad) {
  const result = [];
  for (const [s, e] of segments) {
    let pieces = [[s, e]];
    for (const [fs, fe] of spans) {
      const c0 = fs + pad, c1 = fe - pad;
      if (c1 <= c0) continue;
      const nxt = [];
      for (const [a, b] of pieces) {
        if (c1 <= a || c0 >= b) { nxt.push([a, b]); continue; }
        if (c0 > a) nxt.push([a, c0]);
        if (c1 < b) nxt.push([c1, b]);
      }
      pieces = nxt;
    }
    for (const p of pieces) if (p[1] - p[0] > 0.1) result.push(p);
  }
  return result;
}
function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "class") n.className = v; else if (k.startsWith("on")) n[k] = v;
    else n.setAttribute(k, v);
  }
  for (const k of kids) n.append(k);
  return n;
}

// ---------- table ----------
function renderRows() {
  const tbody = $("rows");
  tbody.replaceChildren();
  for (const c of DATA.chapters) {
    const id2 = String(c.id).padStart(2, "0");
    const keep = el("input", {type: "checkbox", "aria-label": "Keep chapter " + c.id});
    keep.checked = c.keep;
    keep.disabled = MODE !== "serve";
    const word = el("span", {}, c.keep ? "Kept" : "Dropped");
    keep.onchange = () => {
      c.keep = keep.checked; word.textContent = c.keep ? "Kept" : "Dropped";
      tr.classList.toggle("dropped", !c.keep); changed();
    };
    const thumb = el("button", {class: "thumb", type: "button", "aria-label": "Enlarge chapter " + c.id + " thumbnail"},
      el("img", {src: THUMB_BASE + "chapter_" + id2 + ".jpg", alt: "Chapter " + c.id + " thumbnail", loading: "lazy"}));
    thumb.onclick = () => openBox(thumb);
    const play = el("button", {class: "btn soft small", type: "button", "aria-label": "Play chapter " + c.id}, "Play");
    play.onclick = () => playChapter(c);
    const note = el("input", {class: "note", type: "text", maxlength: "500", placeholder: "Add a note",
      "aria-label": "Note for chapter " + c.id});
    note.value = c.note || "";
    note.oninput = () => { c.note = note.value; changed(); };
    const tr = el("tr", {id: "ch-" + c.id, class: c.keep ? "" : "dropped"},
      el("td", {}, el("div", {class: "keepwrap"}, el("label", {class: "switch"}, keep, el("span")), word)),
      el("td", {class: "num"}, String(c.id)),
      el("td", {class: "num"}, fmt(c.start)),
      el("td", {class: "num"}, fmt(c.end)),
      el("td", {class: "num"}, c.length),
      el("td", {}, el("span", {class: "badge" + (c.idle_pct >= 60 ? " high" : "")}, c.idle_pct + "% idle")),
      el("td", {}, thumb),
      el("td", {}, play),
      el("td", {class: "serve-only"}, note));
    tbody.append(tr);
  }
}

// ---------- player ----------
const player = $("player");
let stopAt = null;
function playChapter(c) {
  document.querySelectorAll("tr.active").forEach(r => r.classList.remove("active"));
  $("ch-" + c.id).classList.add("active");
  $("player-label").textContent = "Chapter " + c.id + " · " + fmt(c.start) + " to " + fmt(c.end);
  stopAt = c.end;
  const go = () => { player.currentTime = c.start; player.play().catch(() => {}); };
  if (player.readyState >= 1) go(); else player.addEventListener("loadedmetadata", go, {once: true});
}
player.addEventListener("timeupdate", () => {
  if (stopAt !== null && player.currentTime >= stopAt) { player.pause(); stopAt = null; }
});
player.addEventListener("seeking", () => {
  const row = document.querySelector("tr.active");
  if (!row) return;
  const c = DATA.chapters.find(x => "ch-" + x.id === row.id);
  if (c && (player.currentTime < c.start - 0.5 || player.currentTime > c.end + 0.5)) stopAt = null;
});

// ---------- lightbox ----------
const box = $("box"), big = box.querySelector("img");
let lastThumb = null;
function openBox(btn) {
  const img = btn.querySelector("img");
  big.src = img.src; big.alt = img.alt; lastThumb = btn;
  box.classList.add("on"); $("close").focus();
}
function closeBox() { box.classList.remove("on"); if (lastThumb) lastThumb.focus(); }
box.onclick = closeBox;
document.addEventListener("keydown", e => { if (e.key === "Escape" && box.classList.contains("on")) closeBox(); });

// ---------- settings + estimate ----------
function settings() {
  return {target: $("target").value.trim(), pad: parseFloat($("pad").value),
          max_speed: parseFloat($("maxspeed").value), keep_idle: $("keepidle").checked};
}
function updateEstimate() {
  const kept = DATA.chapters.filter(c => c.keep).map(c => [c.start, c.end]);
  const keptSecs = kept.reduce((a, [s, e]) => a + e - s, 0);
  $("stats").textContent = DATA.chapters.length + " chapters · " + fmt(DATA.duration) + " total · "
    + DATA.chapters.filter(c => c.keep).length + " kept (" + fmt(keptSecs) + ")";
  if (MODE !== "serve") return;
  const s = settings(), est = $("estimate");
  const target = parseTime(s.target);
  if (!kept.length) { est.innerHTML = '<span class="error">Every chapter is dropped. Keep at least one.</span>'; $("render").disabled = true; return; }
  if (!(target > 0)) { est.innerHTML = '<span class="error">Write the final length like 5:00 or 300.</span>'; $("render").disabled = true; return; }
  const segs = s.keep_idle ? kept : subtract(kept, DATA.idle || [], isNaN(s.pad) ? 0.5 : s.pad);
  const content = segs.reduce((a, [x, y]) => a + y - x, 0);
  let speed = Math.max(1, content / target);
  const cap = isNaN(s.max_speed) ? 4 : s.max_speed;
  let warn = "";
  if (speed > cap) { warn = '<span class="note-warn">Needs ' + speed.toFixed(1) + "x, capped at " + cap + "x. Drop more chapters to reach the target.</span>"; speed = cap; }
  est.innerHTML = "Kept <b>" + fmt(keptSecs) + "</b> → after idle cuts <b>" + fmt(content)
    + "</b> → speed <b>" + speed.toFixed(2) + "x</b> → final about <b>" + fmt(content / speed) + "</b>" + warn;
  $("render").disabled = jobRunning;
}

// ---------- saving ----------
let saveTimer = null, saving = Promise.resolve();
function changed() {
  updateEstimate();
  if (MODE !== "serve") return;
  $("save-status").textContent = "Unsaved changes";
  clearTimeout(saveTimer);
  saveTimer = setTimeout(save, 500);
}
function save() {
  clearTimeout(saveTimer);
  saving = saving.then(async () => {
    $("save-status").textContent = "Saving…";
    const body = {chapters: DATA.chapters.map(c => ({id: c.id, keep: c.keep, note: c.note || ""}))};
    const s = settings();
    if (parseTime(s.target) > 0) body.settings = s;
    try {
      const r = await fetch("/api/chapters", {method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || r.status);
      $("save-status").textContent = "Saved to chapters.json";
    } catch (e) {
      $("save-status").innerHTML = "";
      $("save-status").append(el("span", {class: "error"}, "Not saved: " + e.message));
    }
  });
  return saving;
}

// ---------- render job ----------
let jobRunning = false, pollTimer = null;
async function startRender() {
  await save();
  $("render").disabled = true;
  try {
    const r = await fetch("/api/render", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(settings())});
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || r.status);
    showJob(j);
    poll();
  } catch (e) {
    $("job").classList.remove("hidden");
    $("job-status").innerHTML = "";
    $("job-status").append(el("span", {class: "error"}, "Render didn't start: " + e.message));
    $("render").disabled = false;
  }
}
function showJob(j) {
  if (!j || j.state === "idle") {
    if (j && j.has_output) showResult(j);
    return;
  }
  jobRunning = j.state === "running";
  $("job").classList.remove("hidden");
  const pct = j.state === "done" ? 100 : (j.final_secs ? Math.min(99, 100 * j.done_secs / j.final_secs) : 2);
  $("bar").style.width = pct + "%";
  document.querySelector(".bar").setAttribute("aria-valuenow", String(Math.round(pct)));
  const st = $("job-status");
  st.innerHTML = "";
  if (j.state === "running") st.textContent = "Rendering… " + fmt(j.done_secs || 0) + (j.final_secs ? " of " + fmt(j.final_secs) : "");
  if (j.state === "done") st.textContent = "Done.";
  if (j.state === "failed") st.append(el("span", {class: "error"}, "Render failed. Log below."));
  $("log").textContent = j.log || "";
  $("log").classList.toggle("hidden", j.state !== "failed");
  if (j.state === "done") showResult(j);
  $("render").disabled = jobRunning;
  $("render").textContent = jobRunning ? "Rendering…" : "Render video";
}
function showResult(j) {
  $("result").classList.remove("hidden");
  $("result-video").src = "/output?t=" + Date.now();
  $("result-path").textContent = j.output || (DATA.video.replace(/\.[^.\/]+$/, "") + "_short.mp4");
}
async function poll() {
  clearTimeout(pollTimer);
  try {
    const j = await (await fetch("/api/render")).json();
    showJob(j);
    if (j.state === "running") pollTimer = setTimeout(poll, 1000);
  } catch (e) { pollTimer = setTimeout(poll, 2000); }
}

// ---------- boot ----------
async function boot() {
  document.querySelectorAll(MODE === "serve" ? ".static-only" : ".serve-only")
    .forEach(n => n.classList.add("hidden"));
  if (MODE === "serve") DATA = await (await fetch("/api/chapters")).json();
  const name = DATA.video.split("/").pop();
  document.title = "vidcut · " + name;
  $("title").textContent = name;
  $("serve-cmd").textContent = 'vidcut serve "' + DATA.video + '"';
  player.src = VIDEO_SRC;
  const s = DATA.settings || {};
  if (s.target) $("target").value = s.target;
  if (s.pad !== undefined) $("pad").value = s.pad;
  if (s.max_speed !== undefined) $("maxspeed").value = s.max_speed;
  $("keepidle").checked = !!s.keep_idle;
  for (const id of ["target", "pad", "maxspeed", "keepidle"]) $(id).addEventListener("input", changed);
  $("render").onclick = startRender;
  renderRows();
  updateEstimate();
  if (MODE === "serve") poll();
}
boot();
</script></body></html>"""


def page_html(data, mode="static"):
    """Build the page. `data` is chapters.json (static mode) or None (serve mode)."""
    if mode == "serve":
        video_src, thumb_base, payload, title = "/video", "/thumbs/", "null", "vidcut"
    else:
        name = Path(data["video"]).name
        video_src = "../" + quote(name)
        thumb_base = "thumbs/"
        payload = json.dumps(data)
        title = "vidcut · " + escape(name)
    payload = payload.replace("</", "<\\/")
    return (TEMPLATE
            .replace("__CSS__", CSS)
            .replace("__TITLE__", title)
            .replace("__MODE__", mode)
            .replace("__VIDEO_SRC__", video_src.replace('"', "%22"))
            .replace("__THUMB_BASE__", thumb_base)
            .replace("__DATA__", payload))
