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
.head-row{display:flex;align-items:flex-start;justify-content:space-between;gap:var(--step-5);flex-wrap:wrap}
.opener{display:flex;flex-direction:column;align-items:flex-end;gap:var(--step-2);max-width:100%}
.opener .status{color:var(--on-brand-muted);max-width:420px;text-align:right}
.opener .status .error{color:#ffb4a8}
.opener form{display:flex;gap:var(--step-2);flex-wrap:wrap;justify-content:flex-end}
.opener input{font-family:var(--font-mono);font-size:13px;width:340px;max-width:100%}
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
input.note.title{min-width:0;width:100%;color:var(--void);font-weight:500}
#rows td{width:1%;white-space:nowrap}
#rows td.titlecell{width:auto;max-width:0;white-space:normal}
.title-wrap{display:flex;align-items:center;gap:var(--step-1);min-width:0}
.title-text{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
  color:var(--void);font-weight:500;font-size:14px}
.title-text.empty{color:var(--ash);font-weight:400}
tr.dropped .title-text{color:var(--ash)}
.icon-btn{flex:none;display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;
  padding:0;border:0;border-radius:var(--radius-pill);background:transparent;color:var(--pine);cursor:pointer;
  transition:background var(--dur-base) var(--ease-std)}
.icon-btn:hover{background:var(--warm);color:var(--void)}
@media (pointer:coarse){.icon-btn{width:var(--hit);height:var(--hit)}}
.note-wrap{position:relative;display:flex;align-items:center;gap:var(--step-1);min-width:0;margin-top:2px}
.note-text{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
  color:var(--ash);font-size:13px}
.icon-btn.small{width:28px;height:28px}
.icon-btn.small svg{width:15px;height:15px}
@media (pointer:coarse){.icon-btn.small{width:var(--hit);height:var(--hit)}}
.link-cta{display:inline-flex;align-items:center;gap:4px;min-height:28px;padding:0 var(--step-2) 0 4px;
  margin-left:-4px;border:0;border-radius:var(--radius-pill);background:transparent;color:var(--blue-deep);
  font-size:13px;font-weight:500;cursor:pointer;transition:background var(--dur-base) var(--ease-std)}
.link-cta:hover{background:var(--grape-ice)}
@media (pointer:coarse){.link-cta{min-height:var(--hit)}}
.pop{position:fixed;z-index:50;width:340px;max-width:calc(100vw - 16px);
  padding:var(--step-3);background:var(--card);border-radius:var(--radius-xl);box-shadow:0 0 1px 0 rgba(0,0,0,.2),
  0 0 4px 0 rgba(0,0,0,.02),0 12px 32px 0 rgba(0,0,0,.08)}
@media (prefers-color-scheme:dark){.pop{box-shadow:0 12px 32px rgba(0,0,0,.5);border:1px solid var(--line)}}
.pop input.note{width:100%}
.pop-hint{margin:var(--step-2) 0 0;font-size:12px;color:var(--ash)}
.range-row{display:flex;align-items:center;gap:2px}
.speed-sel{min-height:36px;padding:0 var(--step-2);border-radius:var(--radius-md);border:1px solid var(--line-strong);
  background:var(--card);color:var(--ink);font-family:var(--font-mono);font-size:13px;cursor:pointer}
.speed-sel:focus-visible{outline:2px solid var(--focus-ring);outline-offset:2px}
@media (pointer:coarse){.speed-sel{min-height:var(--hit)}}
.speed-text{font-family:var(--font-mono);font-size:13px;color:var(--pine)}
.trim-pop{width:380px}
.pop-title{margin:0 0 var(--step-3);font-weight:600;color:var(--void);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trim-field{display:grid;grid-template-columns:64px minmax(0,1fr) auto;align-items:center;gap:var(--step-2);
  margin-bottom:var(--step-2);font-size:13px;color:var(--pine)}
.trim-field input.note{font-family:var(--font-mono)}
.pop-actions{display:flex;gap:var(--step-2);justify-content:flex-end;margin:var(--step-2) 0}
.trim-pop hr{border:0;border-top:1px solid var(--line);margin:var(--step-3) 0}
.pop-hint.error{color:var(--err)}
.btn.ghost{background:transparent;color:var(--blue-deep)}
.btn.ghost:hover{background:var(--grape-ice)}
.track .seg.fixed{box-shadow:inset 0 -3px 0 var(--warn),inset -1px 0 0 var(--card)}
.timecell{display:flex;flex-direction:column;gap:2px;white-space:nowrap}
.timecell .range{font-family:var(--font-mono);font-size:13px;color:var(--void)}
.timecell .meta{display:flex;align-items:center;gap:var(--step-2);font-size:12px;color:var(--pine)}
.timecell .len{font-family:var(--font-mono)}
.timecell .badge{min-width:0;padding:0 var(--step-2);font-size:12px}
tr.dropped .timecell .range{color:var(--ash);text-decoration:line-through}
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
.timeline{grid-column:1/-1}
.tl-head{display:flex;align-items:center;gap:var(--step-4);flex-wrap:wrap;padding:var(--step-5) var(--step-5) 0}
.tl-head h2{padding:0;margin-right:auto}
.seg-ctl{display:inline-flex;gap:4px;padding:4px;border-radius:var(--radius-pill);background:var(--warm)}
.seg-ctl button{min-height:36px;padding:0 var(--step-4);border:0;border-radius:var(--radius-pill);
  background:transparent;color:var(--pine);font-size:14px;font-weight:500;cursor:pointer;
  transition:background var(--dur-base) var(--ease-std),color var(--dur-base) var(--ease-std)}
.seg-ctl button[aria-checked=true]{background:var(--card);color:var(--void);box-shadow:var(--gw-shadow-card)}
@media (pointer:coarse){.seg-ctl button{min-height:var(--hit)}}
.rate{display:flex;align-items:center;gap:var(--step-2);color:var(--pine);font-size:14px;font-weight:500}
.rate select{min-height:var(--hit);padding:0 var(--step-3);border-radius:var(--radius-md);
  border:1px solid var(--line-strong);background:var(--card);color:var(--ink);font-family:var(--font-mono);font-size:14px}
.rate select:focus-visible{outline:2px solid var(--focus-ring);outline-offset:2px}
.tl-row{display:grid;grid-template-columns:64px minmax(0,1fr) 132px;align-items:center;gap:var(--step-3);
  margin-bottom:var(--step-3)}
@media (max-width:767px){.tl-row{grid-template-columns:1fr}.tl-time{text-align:left}}
.tl-label{font-size:13px;font-weight:500;color:var(--pine)}
.tl-time{font-family:var(--font-mono);font-size:12px;color:var(--ink);text-align:right;white-space:nowrap}
.track{position:relative;height:40px;border-radius:var(--radius-sm);background:var(--warm);cursor:pointer;
  overflow:hidden}
.track:focus-visible{outline:2px solid var(--focus-ring);outline-offset:2px}
.track .seg{position:absolute;top:0;bottom:0;background:var(--blue);color:var(--on-brand);
  font-family:var(--font-mono);font-size:11px;display:flex;align-items:center;justify-content:center;
  box-shadow:inset -1px 0 0 var(--card);overflow:hidden}
.track .seg.alt{background:var(--grape-glow)}
.track .seg.dropped{background:repeating-linear-gradient(135deg,var(--line) 0 2px,transparent 2px 7px);
  color:var(--ash)}
.track .idle{position:absolute;top:0;bottom:0;pointer-events:none;
  background:repeating-linear-gradient(135deg,rgba(255,255,255,.6) 0 3px,transparent 3px 7px)}
.edit-inner{position:relative;height:100%}
.track .seg.sel{box-shadow:inset 0 0 0 3px var(--warn);z-index:1}
.playhead{position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:var(--void);
  box-shadow:0 0 0 1px var(--card);pointer-events:none;z-index:2}
.legend{display:flex;gap:var(--step-4);flex-wrap:wrap;align-items:center;margin:var(--step-2) 0 0}
.sw{display:inline-block;width:14px;height:14px;border-radius:4px;vertical-align:-2px;margin-right:6px}
.sw-kept{background:var(--blue)}
.sw-fixed{background:var(--blue);box-shadow:inset 0 -4px 0 var(--warn)}
.sw-idle{background:var(--blue) repeating-linear-gradient(135deg,rgba(255,255,255,.6) 0 3px,transparent 3px 7px)}
.sw-dropped{background:var(--warm) repeating-linear-gradient(135deg,var(--line-strong) 0 2px,transparent 2px 7px)}
.toprow{grid-column:1/-1;display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:var(--step-6);align-items:start}
.toprow>.card:not(.finalcut){position:sticky;top:var(--step-6)}
.toprow .finalcut{order:-1}
@media (max-width:1100px){.toprow{grid-template-columns:1fr}.toprow>.card{position:static}}
.finalcut .player-label{margin:0;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.stage{display:flex;justify-content:center;align-items:center;background:#000;border-radius:var(--radius-lg);
  overflow:hidden;min-height:200px}
.stage video#final{width:auto;height:auto;max-width:100%;max-height:62vh;border-radius:0;cursor:pointer}
.stage.landscape video#final{width:100%;max-height:70vh}
.stage.portrait video#final{height:62vh}
@media (max-width:767px){.stage.portrait video#final{height:auto;max-height:70vh}}
.fc-controls{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;
  gap:var(--step-3);margin-top:var(--step-3)}
.fc-controls .btn{min-width:84px}
#fc-seek{width:100%;min-height:var(--hit);accent-color:var(--blue);cursor:pointer}
#fc-seek:focus-visible{outline:2px solid var(--focus-ring);outline-offset:2px}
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
  <div class="head-row">
    <div>
      <p class="eyebrow">vidcut · chapter editor</p>
      <h1 id="title">__TITLE__</h1>
      <p class="stats" id="stats"></p>
    </div>
    <div class="opener serve-only">
      <div class="row">
        <button class="btn soft small" id="open-toggle" type="button" aria-expanded="false" aria-controls="open-form">Type a path</button>
        <button class="btn primary small" id="open" type="button">Open video…</button>
      </div>
      <form id="open-form" class="hidden">
        <input id="open-path" type="text" placeholder="/full/path/to/recording.mp4"
               aria-label="Video path" autocomplete="off" spellcheck="false">
        <button class="btn soft small" type="submit">Open</button>
      </form>
      <p class="status" id="open-status" aria-live="polite"></p>
    </div>
  </div>
</header>
<main>
  <div class="toprow">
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
      <label class="check"><input id="fill" type="checkbox"> Stretch blocks to reach the final length</label>
      <label class="check"><input id="maskpii" type="checkbox"> Hide personal data and names</label>
      <div id="mask-box" class="hidden">
        <label class="player-label" for="maskterms">Also hide these words (comma separated)</label>
        <input id="maskterms" type="text" placeholder="Acme, Project X" style="width:100%">
        <p class="status">The text read on screen is sent to Claude to find names. Check the result before sharing it.</p>
      </div>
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
    <section class="card finalcut" aria-labelledby="final-h">
      <div class="tl-head">
        <h2 id="final-h">Final cut preview</h2>
        <p class="player-label" id="final-label">Kept parts back to back, at render speed. Nothing is rendered.</p>
      </div>
      <div class="body">
        <div class="stage" id="fc-stage"><video id="final" preload="metadata" playsinline></video></div>
        <div class="fc-controls">
          <button class="btn primary small" id="fc-play" type="button">Play</button>
          <input type="range" id="fc-seek" min="0" max="1" step="0.1" value="0" aria-label="Final cut position">
          <span class="tl-time" id="fc-time">0:00 / 0:00</span>
        </div>
      </div>
    </section>
  </div>
  <section class="card timeline" aria-labelledby="timeline-h">
    <div class="tl-head">
      <h2 id="timeline-h">Timeline</h2>
      <label class="rate" for="rate">Playback speed
        <select id="rate">
          <option value="0.5">0.5x</option><option value="0.75">0.75x</option>
          <option value="1" selected>1x</option><option value="1.25">1.25x</option>
          <option value="1.5">1.5x</option><option value="2">2x</option>
          <option value="3">3x</option><option value="4">4x</option>
        </select></label>
      <span class="status" id="rate-eff" aria-live="polite"></span>
      <button class="btn soft small serve-only" id="cut-remove" type="button" disabled
              title="Remove the selected block from the final cut (Delete)">Remove block</button>
    </div>
    <div class="body">
      <div class="tl-row"><span class="tl-label">Original</span>
        <div class="track" id="track-orig" tabindex="0" role="slider" aria-label="Original timeline"
             aria-valuemin="0" aria-valuenow="0"></div>
        <span class="tl-time" id="time-orig"></span></div>
      <div class="tl-row"><span class="tl-label">Edited</span>
        <div class="track" id="track-edit" tabindex="0" role="slider" aria-label="Edited timeline"
             aria-valuemin="0" aria-valuenow="0"></div>
        <span class="tl-time" id="time-edit"></span></div>
      <p class="legend status">
        <span><i class="sw sw-kept"></i>Kept chapter</span>
        <span><i class="sw sw-idle"></i>Idle, cut</span>
        <span><i class="sw sw-dropped"></i>Dropped chapter</span>
        <span><i class="sw sw-fixed"></i>Own speed</span>
        <span id="tl-note"></span>
      </p>
    </div>
  </section>
  <section class="card" aria-labelledby="chapters-h">
    <div class="tl-head">
      <h2 id="chapters-h">Chapters</h2>
      <button class="btn ghost small serve-only" id="undo" type="button" disabled
              title="Undo the last trim, split or removed block (Cmd or Ctrl + Z)">Undo</button>
    </div>
    <div class="body tablewrap"><table>
      <thead><tr><th>Keep</th><th class="num">#</th><th>Title</th><th>Time</th><th>Speed</th><th>Thumbnail</th><th>Watch</th></tr></thead>
      <tbody id="rows"></tbody>
    </table></div>
  </section>
  <aside class="side">
    <section class="card" aria-labelledby="player-h">
      <h2 id="player-h">Source</h2>
      <div class="body">
        <p class="player-label" id="player-label">Pick a chapter and press Play.</p>
        <video id="player" controls preload="metadata" playsinline></video>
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
const PENCIL = '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
  + '<path fill="currentColor" d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zm17.71-10.21a1 1 0 0 0 0-1.41'
  + 'l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z"/></svg>';
function titleEditor(c) {
  const wrap = el("div", {class: "title-wrap"});
  const label = el("span", {class: "title-text"});
  const show = () => {
    label.textContent = c.title || "Untitled";
    label.title = c.title || "";
    label.classList.toggle("empty", !c.title);
  };
  show();
  if (MODE !== "serve") { wrap.append(label); return wrap; }
  const edit = el("button", {class: "icon-btn", type: "button", title: "Edit title",
    "aria-label": "Edit title of chapter " + c.id});
  edit.innerHTML = PENCIL;
  const start = () => {
    const input = el("input", {class: "note title", type: "text", maxlength: "120",
      "aria-label": "Title of chapter " + c.id});
    input.value = c.title || "";
    let done = false;
    const finish = (save, refocus) => {
      if (done) return;
      done = true;
      const v = input.value.trim();
      if (save && v !== (c.title || "")) { c.title = v; changed(); }
      wrap.replaceChildren(label, edit);
      show();
      if (refocus) edit.focus();
    };
    input.onkeydown = e => {
      if (e.key === "Enter") { e.preventDefault(); finish(true, true); }
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); finish(false, true); }
    };
    input.onblur = () => finish(true, false);
    wrap.replaceChildren(input);
    input.focus();
    input.select();
  };
  edit.onclick = start;
  label.ondblclick = start;
  wrap.append(label, edit);
  return wrap;
}
const PLUS = '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
  + '<path fill="currentColor" d="M11 5h2v6h6v2h-6v6h-2v-6H5v-2h6z"/></svg>';
function noteEditor(c) {
  const wrap = el("div", {class: "note-wrap"});
  const render = () => {
    wrap.replaceChildren();
    if (c.note) {
      const text = el("span", {class: "note-text", title: c.note}, c.note);
      wrap.append(text);
      if (MODE === "serve") {
        const edit = el("button", {class: "icon-btn small", type: "button", title: "Edit note",
          "aria-label": "Edit note of chapter " + c.id});
        edit.innerHTML = PENCIL;
        edit.onclick = () => open(edit);
        text.ondblclick = () => open(edit);
        wrap.append(edit);
      }
    } else if (MODE === "serve") {
      const cta = el("button", {class: "link-cta", type: "button",
        "aria-label": "Add a note to chapter " + c.id});
      cta.innerHTML = PLUS + "<span>Add note</span>";
      cta.onclick = () => open(cta);
      wrap.append(cta);
    }
  };
  const open = () => {
    const pop = el("div", {class: "pop", role: "dialog", "aria-label": "Note for chapter " + c.id});
    const input = el("input", {class: "note", type: "text", maxlength: "500", placeholder: "Write a note",
      "aria-label": "Note for chapter " + c.id});
    input.value = c.note || "";
    pop.append(input, el("p", {class: "pop-hint"}, "Enter to save · Esc to cancel"));
    let done = false;
    const finish = (save, refocus) => {
      if (done) return;
      done = true;
      const v = input.value.trim();
      if (save && v !== (c.note || "")) { c.note = v; changed(); }
      render();
      if (refocus) { const b = wrap.querySelector("button"); if (b) b.focus(); }
    };
    input.onkeydown = e => {
      if (e.key === "Enter") { e.preventDefault(); finish(true, true); }
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); finish(false, true); }
    };
    input.onblur = () => finish(true, false);
    const onScroll = () => { window.removeEventListener("scroll", onScroll, true); finish(true, false); };
    window.addEventListener("scroll", onScroll, true);
    wrap.append(pop);
    const r = wrap.getBoundingClientRect(), w = Math.min(340, window.innerWidth - 16);
    pop.style.left = Math.max(8, Math.min(r.left - 8, window.innerWidth - w - 8)) + "px";
    pop.style.top = (r.bottom + 6 + 90 > window.innerHeight ? r.top - 6 - 90 : r.bottom + 6) + "px";
    input.focus();
    input.select();
  };
  render();
  return wrap;
}
const SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4, 6, 8];
const SCISSORS = '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
  + '<path fill="currentColor" d="M9.64 7.64A4 4 0 1 0 6 10c.59 0 1.14-.13 1.64-.36L10 12l-2.36 2.36A4 4 0 1 0 9.64 16.36'
  + 'L12 14l7 7h3v-1L9.64 7.64zM6 8a2 2 0 1 1 0-4 2 2 0 0 1 0 4zm0 12a2 2 0 1 1 0-4 2 2 0 0 1 0 4zm6-7.5a.5.5 0 1 1 0-1'
  + ' .5.5 0 0 1 0 1zM19 3l-6 6 2 2 7-7V3h-3z"/></svg>';
const thumbName = c => c.thumb || "chapter_" + String(c.id).padStart(2, "0") + ".jpg";
function speedControl(c) {
  if (MODE !== "serve") return el("span", {class: "speed-text"}, c.speed ? c.speed + "x" : "Auto");
  const sel = el("select", {class: "speed-sel", "aria-label": "Speed of chapter " + c.id});
  sel.append(el("option", {value: ""}, "Auto"));
  for (const v of SPEEDS) sel.append(el("option", {value: String(v)}, v + "x"));
  if (c.speed && !SPEEDS.includes(c.speed)) sel.append(el("option", {value: String(c.speed)}, c.speed + "x"));
  sel.value = c.speed ? String(c.speed) : "";
  sel.onchange = () => { c.speed = sel.value ? parseFloat(sel.value) : null; changed(); };
  return sel;
}
function renderRows() {
  const tbody = $("rows");
  tbody.replaceChildren();
  for (const c of DATA.chapters) {
    const keep = el("input", {type: "checkbox", "aria-label": "Keep chapter " + c.id});
    keep.checked = c.keep;
    keep.disabled = MODE !== "serve";
    keep.onchange = () => { c.keep = keep.checked; tr.classList.toggle("dropped", !c.keep); changed(); };
    const thumb = el("button", {class: "thumb", type: "button", "aria-label": "Enlarge chapter " + c.id + " thumbnail"},
      el("img", {src: THUMB_BASE + thumbName(c), alt: "Chapter " + c.id + " thumbnail", loading: "lazy"}));
    thumb.onclick = () => openBox(thumb);
    const play = el("button", {class: "btn soft small", type: "button", "aria-label": "Play chapter " + c.id}, "Play");
    play.onclick = () => playChapter(c);
    const range = el("span", {class: "range"}, fmt(c.start) + "–" + fmt(c.end));
    const rangeRow = el("span", {class: "range-row"}, range);
    if (MODE === "serve") {
      const cut = el("button", {class: "icon-btn small", type: "button", title: "Trim or split",
        "aria-label": "Trim or split chapter " + c.id});
      cut.innerHTML = SCISSORS;
      cut.onclick = () => openTrim(c, cut);
      rangeRow.append(cut);
    }
    const tr = el("tr", {id: "ch-" + c.id, class: c.keep ? "" : "dropped"},
      el("td", {}, el("label", {class: "switch"}, keep, el("span"))),
      el("td", {class: "num"}, String(c.id)),
      el("td", {class: "titlecell"}, titleEditor(c), noteEditor(c)),
      el("td", {}, el("div", {class: "timecell"}, rangeRow,
        el("span", {class: "meta"}, el("span", {class: "len"}, c.length),
          el("span", {class: "badge" + (c.idle_pct >= 60 ? " high" : "")}, c.idle_pct + "% idle")))),
      el("td", {}, speedControl(c)),
      el("td", {}, thumb),
      el("td", {}, play));
    tbody.append(tr);
  }
}

// ---------- trim and split ----------
let trimPop = null;
function closeTrim() {
  if (!trimPop) return;
  trimPop.cleanup();
  trimPop.node.remove();
  const back = trimPop.anchor; trimPop = null;
  if (back && document.body.contains(back)) back.focus();
}
function preciseTime(t) {
  const m = Math.floor(t / 60), sec = t - m * 60;
  return m + ":" + (sec < 10 ? "0" : "") + sec.toFixed(1);
}
function openTrim(c, anchor) {
  closeTrim();
  const i = DATA.chapters.indexOf(c);
  const lo = i > 0 ? DATA.chapters[i - 1].end : 0;
  const hi = i < DATA.chapters.length - 1 ? DATA.chapters[i + 1].start : DATA.duration;
  const pt = player.currentTime || 0;
  if (!(pt > c.start && pt < c.end)) { stopAt = null; player.pause(); player.currentTime = c.start; }
  const field = (label, id, value) => {
    const input = el("input", {class: "note", id, type: "text", inputmode: "decimal", value: preciseTime(value),
      "aria-label": label + " of chapter " + c.id});
    const use = el("button", {class: "btn ghost small", type: "button", title: "Use the Source player's time"}, "Player time");
    use.onclick = () => { input.value = preciseTime(player.currentTime || 0); input.focus(); };
    return [el("div", {class: "trim-field"}, el("label", {for: id}, label), input, use), input];
  };
  const [startRow, startIn] = field("Start", "trim-start", c.start);
  const [endRow, endIn] = field("End", "trim-end", c.end);
  const mid = pt > c.start + 0.5 && pt < c.end - 0.5 ? pt : (c.start + c.end) / 2;
  const [splitRow, splitIn] = field("Split at", "trim-split", mid);
  const msg = el("p", {class: "pop-hint", "aria-live": "polite"},
    "Move the Source player to a frame, then press Player time. Allowed: " + preciseTime(lo) + " to " + preciseTime(hi) + ".");
  const apply = el("button", {class: "btn primary small", type: "button"}, "Apply trim");
  const split = el("button", {class: "btn soft small", type: "button"}, "Split here");
  const cancel = el("button", {class: "btn ghost small", type: "button"}, "Cancel");
  const fail = text => { msg.textContent = text; msg.classList.add("error"); };
  apply.onclick = () => {
    const s0 = parseTime(startIn.value), e0 = parseTime(endIn.value);
    if (!(s0 >= 0) || !(e0 > 0)) return fail("Write times like 1:23.5.");
    if (s0 < lo - 0.001 || e0 > hi + 0.001) return fail("Stay between " + preciseTime(lo) + " and " + preciseTime(hi) + ".");
    if (e0 - s0 < 0.5) return fail("The chapter must last at least 0.5 s.");
    if (Math.abs(s0 - c.start) < 0.001 && Math.abs(e0 - c.end) < 0.001) return closeTrim();
    pushUndo("trim of chapter " + c.id);
    c.start = Math.round(s0 * 1000) / 1000; c.end = Math.round(e0 * 1000) / 1000;
    closeTrim(); saveStructure();
  };
  split.onclick = () => {
    const t = parseTime(splitIn.value);
    if (!(t > c.start + 0.5 && t < c.end - 0.5)) return fail("Split inside the chapter, at least 0.5 s from each end.");
    pushUndo("split of chapter " + c.id);
    const second = {...c, start: Math.round(t * 1000) / 1000, thumb: null, note: ""};
    c.end = second.start;
    DATA.chapters.splice(i + 1, 0, second);
    closeTrim(); saveStructure();
  };
  cancel.onclick = closeTrim;
  const node = el("div", {class: "pop trim-pop", role: "dialog", "aria-label": "Trim or split chapter " + c.id},
    el("p", {class: "pop-title"}, "Chapter " + c.id + (c.title ? " · " + c.title : "")),
    startRow, endRow, el("div", {class: "pop-actions"}, apply, cancel),
    el("hr"), splitRow, el("div", {class: "pop-actions"}, split), msg);
  document.body.append(node);
  const place = () => {
    const r = anchor.getBoundingClientRect(), w = node.offsetWidth, h = node.offsetHeight;
    node.style.left = Math.max(8, Math.min(r.left - 8, window.innerWidth - w - 8)) + "px";
    node.style.top = (r.bottom + 6 + h > window.innerHeight ? Math.max(8, r.top - 6 - h) : r.bottom + 6) + "px";
  };
  place();
  const onKey = e => { if (e.key === "Escape") { e.preventDefault(); closeTrim(); } };
  const onDown = e => { if (!node.contains(e.target) && e.target !== anchor && !$("player").contains(e.target)
    && !e.target.closest(".side")) closeTrim(); };
  node.addEventListener("keydown", onKey);
  document.addEventListener("mousedown", onDown, true);
  window.addEventListener("scroll", place, true);
  window.addEventListener("resize", place);
  trimPop = {node, anchor, cleanup() {
    document.removeEventListener("mousedown", onDown, true);
    window.removeEventListener("scroll", place, true);
    window.removeEventListener("resize", place);
  }};
  startIn.focus(); startIn.select();
}
// ---------- undo for trim and split ----------
// Each entry is the chapter layout before a trim or split. Undo restores
// the layout but keeps later edits (keep, title, note, speed) by copying
// them from the current chapter that overlaps each restored one the most.
const undoStack = [];
const layoutOf = () => DATA.chapters.map(c => ({start: c.start, end: c.end, keep: c.keep, title: c.title || "",
  note: c.note || "", speed: c.speed || null, thumb: c.thumb || null}));
function pushUndo(label) {
  undoStack.push({label, chapters: layoutOf()});
  if (undoStack.length > 30) undoStack.shift();
  updateUndo();
}
function updateUndo() {
  const b = $("undo"), top = undoStack[undoStack.length - 1];
  b.disabled = !top;
  b.textContent = top ? "Undo " + top.label : "Undo";
}
function undo() {
  const top = undoStack.pop();
  if (!top) return;
  if (top.cuts) {
    DATA.cuts = top.cuts;
    updateUndo();
    updateEstimate();
    save();
    return;
  }
  const now = layoutOf();
  for (const old of top.chapters) {
    let best = null, bestOv = 0;
    for (const c of now) {
      const ov = Math.min(old.end, c.end) - Math.max(old.start, c.start);
      if (ov > bestOv) { best = c; bestOv = ov; }
    }
    if (best) Object.assign(old, {keep: best.keep, title: best.title, note: best.note, speed: best.speed});
  }
  DATA.chapters = top.chapters;
  updateUndo();
  saveStructure("Undid " + top.label + ", saved");
}
$("undo").onclick = undo;
document.addEventListener("keydown", e => {
  if (MODE !== "serve" || e.key.toLowerCase() !== "z" || !(e.metaKey || e.ctrlKey) || e.shiftKey) return;
  if (e.target.closest("input, textarea, select, [contenteditable]")) return;
  if (!undoStack.length) return;
  e.preventDefault();
  undo();
});

function saveStructure(doneMsg) {
  clearTimeout(saveTimer);
  saving = saving.then(async () => {
    $("save-status").textContent = "Saving…";
    const body = {replace: true, chapters: DATA.chapters.map(c => ({start: c.start, end: c.end, keep: c.keep,
      title: c.title || "", note: c.note || "", speed: c.speed || null, thumb: c.thumb || null}))};
    try {
      const r = await fetch("/api/chapters", {method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
      const j = await r.json();
      if (!r.ok) throw new Error(j.error || r.status);
      DATA = j;
      $("save-status").textContent = doneMsg || "Saved to chapters.json";
    } catch (e) {
      DATA = await (await fetch("/api/chapters")).json();
      $("save-status").innerHTML = "";
      $("save-status").append(el("span", {class: "error"}, "Not saved: " + e.message));
    }
    renderRows();
    updateEstimate();
  });
}

// ---------- player ----------
const player = $("player");
let stopAt = null;
function playChapter(c) {
  document.querySelectorAll("tr.active").forEach(r => r.classList.remove("active"));
  $("ch-" + c.id).classList.add("active");
  $("player-label").textContent = "Chapter " + c.id + (c.title ? " · " + c.title : "") + " · " + fmt(c.start) + " to " + fmt(c.end);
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
          max_speed: parseFloat($("maxspeed").value), keep_idle: $("keepidle").checked, fill: $("fill").checked,
          mask_pii: $("maskpii").checked, mask_terms: $("maskterms").value};
}
function updateEstimate() {
  renderTimeline();
  const kept = DATA.chapters.filter(c => c.keep).map(c => [c.start, c.end]);
  const keptSecs = kept.reduce((a, [s, e]) => a + e - s, 0);
  $("stats").textContent = DATA.chapters.length + " chapters · " + fmt(DATA.duration) + " total · "
    + DATA.chapters.filter(c => c.keep).length + " kept (" + fmt(keptSecs) + ")";
  if (MODE !== "serve") return;
  const s = settings(), est = $("estimate");
  const target = parseTime(s.target);
  if (!kept.length) { est.innerHTML = '<span class="error">Every chapter is dropped. Keep at least one.</span>'; $("render").disabled = true; return; }
  if (!(target > 0)) { est.innerHTML = '<span class="error">Write the final length like 5:00 or 300.</span>'; $("render").disabled = true; return; }
  const speed = plan.speed;
  const warn = plan.capped ? '<span class="note-warn">' + (isFinite(plan.needed) ? "Needs " + plan.needed.toFixed(1) + "x, capped" : "Chapters with their own speed already fill the target; auto parts capped")
    + " at " + speed + "x. Drop chapters or lower fixed speeds to reach the target.</span>" : "";
  const fixed = DATA.chapters.filter(c => c.keep && c.speed).length;
  const under = plan.final < target - 0.5 ? '<span class="note-warn">' + (s.fill
    ? "Only " + fmt(plan.final) + " of footage is available."
    : "Shorter than " + fmt(target) + ". Check \"Stretch blocks\" to fill it.") + "</span>" : "";
  est.innerHTML = "Kept <b>" + fmt(keptSecs) + "</b> → after idle cuts <b>" + fmt(plan.content)
    + "</b> → " + (plan.autoContent > 0 ? "auto speed <b>" + speed.toFixed(2) + "x</b>" : "no auto chapters")
    + (fixed ? " (" + fixed + " with their own speed)" : "")
    + " → final about <b>" + fmt(plan.final) + "</b>" + warn + under;
  $("render").disabled = jobRunning;
}

// ---------- timeline ----------
const finalV = $("final");
// plan.segs: {s, e, sp, off, ch}; off = where the segment starts in the output (seconds)
let plan = {segs: [], content: 0, autoContent: 0, speed: 1, final: 0, capped: false, needed: 1};
// Same rule as fill_pieces() in cli.py.
function fillPieces(pieces, deficit) {
  const gaps = [];
  for (const c of DATA.chapters) {
    if (!c.keep) continue;
    const mine = pieces.filter(p => p.ch === c).map(p => [p.s, p.e]);
    for (const [a, b] of subtract(subtract([[c.start, c.end]], DATA.cuts || [], 0), mine, 0))
      gaps.push({a, b, ch: c, sp: c.speed || 1, before: mine.some(([, e]) => Math.abs(e - a) < 0.001)});
  }
  const caps = gaps.map(g => (g.b - g.a) / g.sp).sort((x, y) => x - y);
  let level = 0, left = deficit;
  for (let n = 0; n < caps.length; n++) {
    const step = (caps[n] - level) * (caps.length - n);
    if (step >= left) { level += left / (caps.length - n); break; }
    level = caps[n]; left -= step;
  }
  const all = pieces.slice();
  for (const g of gaps) {
    const take = Math.min(g.b - g.a, level * g.sp);
    if (take > 0.01) all.push(g.before ? {s: g.a, e: g.a + take, ch: g.ch} : {s: g.b - take, e: g.b, ch: g.ch});
  }
  const merged = [];
  for (const p of all.sort((x, y) => x.s - y.s)) {
    const last = merged[merged.length - 1];
    if (last && last.ch === p.ch && p.s <= last.e + 0.001) last.e = Math.max(last.e, p.e);
    else merged.push({...p});
  }
  return merged;
}
function computePlan() {
  const st = settings(), pad = isNaN(st.pad) ? 0.5 : st.pad;
  let pieces = [];
  for (const c of DATA.chapters) {
    if (!c.keep) continue;
    const r = [[c.start, c.end]];
    let kept = st.keep_idle ? r : subtract(r, DATA.idle || [], pad);
    if (DATA.cuts && DATA.cuts.length) kept = subtract(kept, DATA.cuts, 0);
    for (const [a, b] of kept) pieces.push({s: a, e: b, ch: c});
  }
  const target = parseTime(st.target), cap = isNaN(st.max_speed) ? 4 : st.max_speed;
  if (st.fill && target > 0) {
    const short = target - pieces.reduce((a, p) => a + (p.e - p.s) / (p.ch.speed || 1), 0);
    if (short > 0.05) pieces = fillPieces(pieces, short);
  }
  const fixedOut = pieces.reduce((a, p) => a + (p.ch.speed ? (p.e - p.s) / p.ch.speed : 0), 0);
  const autoContent = pieces.reduce((a, p) => a + (p.ch.speed ? 0 : p.e - p.s), 0);
  let needed = 1;
  if (autoContent > 0 && target > 0) {
    const room = target - fixedOut;
    needed = room > 0 ? Math.max(1, autoContent / room) : Infinity;
  }
  const speed = Math.min(needed, cap);
  let off = 0;
  const segs = pieces.map(p => {
    const sp = p.ch.speed || speed, seg = {s: p.s, e: p.e, sp, off, ch: p.ch};
    off += (p.e - p.s) / sp;
    return seg;
  });
  const content = pieces.reduce((a, p) => a + p.e - p.s, 0);
  plan = {segs, content, autoContent, speed, final: off, capped: needed > cap, needed};
  for (const sel of document.querySelectorAll(".speed-sel"))
    sel.options[0].textContent = "Auto · " + speed.toFixed(2) + "x";
  return plan;
}
const chapterAt = t => DATA.chapters.find(c => t >= c.start && t < c.end);
function srcToOut(t) {
  for (const g of plan.segs) { if (t < g.s) return g.off; if (t <= g.e) return g.off + (t - g.s) / g.sp; }
  return plan.final;
}
function outToSrc(o) {
  for (const g of plan.segs) { const len = (g.e - g.s) / g.sp; if (o <= g.off + len) return g.s + Math.max(0, o - g.off) * g.sp; }
  return plan.segs.length ? plan.segs[plan.segs.length - 1].e : 0;
}
function segAt(t) { return plan.segs.find(g => t >= g.s - 0.05 && t < g.e - 0.03); }
function snapForward(t) {
  for (const g of plan.segs) if (t < g.e) return Math.max(t, g.s);
  return plan.segs.length ? plan.segs[plan.segs.length - 1].e : t;
}
function pct(x, total) { return (total > 0 ? 100 * x / total : 0) + "%"; }
let selected = null;   // {s, e}: block picked on the Edited timeline
function selectBlock(node) {
  selected = node ? {s: +node.dataset.s, e: +node.dataset.e} : null;
  for (const b of $("track-edit").querySelectorAll(".seg"))
    b.classList.toggle("sel", b === node);
  $("cut-remove").disabled = !selected;
}
function removeSelected() {
  if (MODE !== "serve" || !selected) return;
  const prev = DATA.cuts || [];
  undoStack.push({label: "remove", cuts: prev});
  if (undoStack.length > 30) undoStack.shift();
  DATA.cuts = prev.concat([[selected.s, selected.e]]);
  selected = null;
  finalV.pause();
  updateUndo();
  updateEstimate();
  save();
}
function renderTimeline() {
  computePlan();
  const D = DATA.duration, o = $("track-orig"), ed = $("track-edit");
  o.replaceChildren();
  for (const c of DATA.chapters) {
    const b = el("div", {class: "seg " + (c.keep ? "kept" : "dropped") + (c.id % 2 ? "" : " alt"),
      title: "Chapter " + c.id + (c.title ? " · " + c.title : "") + " · " + fmt(c.start) + " to " + fmt(c.end)});
    b.style.left = pct(c.start, D); b.style.width = pct(c.end - c.start, D);
    if ((c.end - c.start) / D > 0.025) b.textContent = c.id;
    o.append(b);
  }
  if (!settings().keep_idle) for (const [s, e] of DATA.idle || []) {
    const i = el("div", {class: "idle"}); i.style.left = pct(s, D); i.style.width = pct(e - s, D); o.append(i);
  }
  for (const [s, e] of DATA.cuts || []) {
    const x = el("div", {class: "seg dropped", title: "Removed · " + fmt(s) + " to " + fmt(e)});
    x.style.left = pct(s, D); x.style.width = pct(e - s, D); o.append(x);
  }
  o.append(el("div", {class: "playhead", id: "ph-orig"}));
  o.setAttribute("aria-valuemax", String(Math.round(D)));
  ed.replaceChildren();
  const inner = el("div", {class: "edit-inner", id: "edit-inner"});
  inner.style.width = plan.final > 0 ? Math.min(100, Math.max(0.5, 100 * plan.final / D)) + "%" : "0";
  for (const g of plan.segs) {
    const b = el("div", {class: "seg kept" + (g.ch.id % 2 === 0 ? " alt" : "") + (g.ch.speed ? " fixed" : ""),
      title: "Chapter " + g.ch.id + (g.ch.title ? " · " + g.ch.title : "") + " · " + g.sp.toFixed(2) + "x"});
    b.style.left = pct(g.off, plan.final); b.style.width = pct((g.e - g.s) / g.sp, plan.final);
    b.dataset.s = g.s; b.dataset.e = g.e;
    if (selected && Math.abs(selected.s - g.s) < 0.001 && Math.abs(selected.e - g.e) < 0.001) b.classList.add("sel");
    inner.append(b);
  }
  if (selected && !inner.querySelector(".sel")) selected = null;
  $("cut-remove").disabled = !selected;
  inner.append(el("div", {class: "playhead", id: "ph-edit"}));
  ed.append(inner);
  ed.setAttribute("aria-valuemax", String(Math.round(plan.final)));
  $("fc-seek").max = String(Math.max(0.1, plan.final));
  $("fc-play").disabled = !plan.segs.length;
  $("tl-note").textContent = plan.segs.length
    ? "Final cut: " + fmt(plan.final) + " of " + fmt(D) + (plan.autoContent > 0 ? ", auto " + plan.speed.toFixed(2) + "x" : "") + (plan.capped ? " (capped)" : "")
    : "Final cut: nothing kept";
  applyRate();
  updatePlayhead();
}

// ---------- final cut player ----------
const fcOut = () => srcToOut(finalV.currentTime || 0);   // seconds of output
function fcSeek(out) {
  finalV.currentTime = outToSrc(Math.max(0, Math.min(plan.final, out)));
  applyRate();
  updatePlayhead();
}
let fcDragging = false;
$("fc-play").onclick = () => {
  if (!plan.segs.length) return;
  if (finalV.paused) {
    if (fcOut() >= plan.final - 0.05) fcSeek(0);
    else finalV.currentTime = snapForward(finalV.currentTime || 0);
    finalV.play().catch(() => {});
  } else finalV.pause();
};
finalV.addEventListener("play", () => { $("fc-play").textContent = "Pause"; });
finalV.addEventListener("pause", () => { $("fc-play").textContent = "Play"; });
finalV.addEventListener("click", () => $("fc-play").click());
finalV.addEventListener("loadedmetadata", () => {
  const land = finalV.videoWidth >= finalV.videoHeight;
  $("fc-stage").classList.toggle("landscape", land);
  $("fc-stage").classList.toggle("portrait", !land);
});
const seekBar = $("fc-seek");
seekBar.addEventListener("pointerdown", () => { fcDragging = true; });
seekBar.addEventListener("pointerup", () => { fcDragging = false; });
seekBar.addEventListener("input", () => fcSeek(parseFloat(seekBar.value)));

function updatePlayhead() {
  const t = player.currentTime || 0, D = DATA.duration;
  const out = srcToOut(finalV.currentTime || 0);
  const po = $("ph-orig"), pe = $("ph-edit");
  if (po) po.style.left = pct(t, D);
  if (pe) pe.style.left = pct(out, plan.final);
  $("time-orig").textContent = fmt(t) + " / " + fmt(D);
  $("time-edit").textContent = fmt(out) + " / " + fmt(plan.final);
  $("fc-time").textContent = fmt(out) + " / " + fmt(plan.final);
  if (!fcDragging) seekBar.value = String(out);
  seekBar.setAttribute("aria-valuetext", fmt(out) + " of " + fmt(plan.final));
  const ch = plan.segs.length ? chapterAt(Math.min(finalV.currentTime || 0, DATA.duration - 0.01)) : null;
  const label = ch && !finalV.paused || (ch && out > 0)
    ? "Chapter " + ch.id + (ch.title ? " · " + ch.title : "")
    : "Kept parts back to back, at render speed. Nothing is rendered.";
  if ($("final-label").textContent !== label) $("final-label").textContent = label;
  $("track-orig").setAttribute("aria-valuenow", String(Math.round(t)));
  $("track-orig").setAttribute("aria-valuetext", fmt(t) + " of " + fmt(D));
  $("track-edit").setAttribute("aria-valuenow", String(Math.round(out)));
  $("track-edit").setAttribute("aria-valuetext", fmt(out) + " of " + fmt(plan.final));
}
function seekTo(t) {
  stopAt = null;
  player.currentTime = Math.max(0, Math.min(DATA.duration, t));
  updatePlayhead();
}
$("track-orig").addEventListener("click", e => {
  const r = e.currentTarget.getBoundingClientRect();
  seekTo((e.clientX - r.left) / r.width * DATA.duration);
});
$("track-edit").addEventListener("click", e => {
  const inner = $("edit-inner"); if (!inner || !plan.final) return;
  const r = inner.getBoundingClientRect();
  if (MODE === "serve") selectBlock(e.target.closest(".seg"));
  fcSeek((e.clientX - r.left) / r.width * plan.final);
});
$("cut-remove").onclick = removeSelected;
$("track-orig").addEventListener("keydown", e => {
  const step = e.shiftKey ? 30 : 5;
  if (e.key === "ArrowRight") { seekTo(player.currentTime + step); e.preventDefault(); }
  if (e.key === "ArrowLeft") { seekTo(player.currentTime - step); e.preventDefault(); }
});
$("track-edit").addEventListener("keydown", e => {
  if (e.key === "Delete" || e.key === "Backspace") { removeSelected(); e.preventDefault(); return; }
  if (e.key === "Escape") { selectBlock(null); return; }
  const step = e.shiftKey ? 30 : 5;
  if (e.key === "ArrowRight") { fcSeek(fcOut() + step); e.preventDefault(); }
  if (e.key === "ArrowLeft") { fcSeek(fcOut() - step); e.preventDefault(); }
  if (e.key === " " || e.key === "Enter") { $("fc-play").click(); e.preventDefault(); }
});

// ---------- speed ----------
function userRate() { return parseFloat($("rate").value) || 1; }
function applyRate() {
  const user = userRate();
  player.defaultPlaybackRate = player.playbackRate = user;
  const g = segAt(finalV.currentTime || 0) || plan.segs[0];
  const fc = Math.min(16, (g ? g.sp : plan.speed) * user);
  if (Math.abs(finalV.playbackRate - fc) > 0.001) finalV.playbackRate = fc;
  finalV.defaultPlaybackRate = fc;
  $("rate-eff").textContent = "Source " + user + "x · Final cut " + fc.toFixed(2) + "x now";
}
$("rate").addEventListener("change", applyRate);

// Final cut: jump over dropped chapters and idle stretches while playing.
function tick() {
  if (!finalV.paused && !finalV.seeking && plan.segs.length) {
    const t = finalV.currentTime, g = segAt(t);
    if (g) {
      const want = Math.min(16, g.sp * userRate());
      if (Math.abs(finalV.playbackRate - want) > 0.001) { finalV.playbackRate = want; applyRate(); }
    } else {
      const next = plan.segs.find(x => x.s > t);
      if (!next) finalV.pause(); else finalV.currentTime = next.s;
    }
  }
  updatePlayhead();
  requestAnimationFrame(tick);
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
    const body = {cuts: DATA.cuts || [], chapters: DATA.chapters.map(c => ({id: c.id, title: c.title || "", keep: c.keep, note: c.note || "", speed: c.speed || null}))};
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
  if (j.state === "running" && j.stage) st.textContent = j.stage.replace("Masking: ", "Hiding: ");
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

// ---------- open another video ----------
let openTimer = null;
function openMsg(text, isError) {
  const st = $("open-status");
  st.innerHTML = "";
  if (text) st.append(isError ? el("span", {class: "error"}, text) : text);
}
async function openVideo(path) {
  if (jobRunning) { openMsg("Wait for the render to finish first.", true); return; }
  await save();
  $("open").disabled = true;
  openMsg(path ? "Opening…" : "Choose a video in the file dialog…");
  try {
    const r = await fetch("/api/open", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(path ? {path} : {})});
    const j = await r.json();
    if (!r.ok) {
      if (!path && /picker/i.test(j.error || "")) $("open-form").classList.remove("hidden");
      throw new Error(j.error || r.status);
    }
    showOpen(j);
  } catch (e) {
    openMsg("Couldn't open: " + e.message, true);
    $("open").disabled = false;
  }
}
function showOpen(j) {
  clearTimeout(openTimer);
  const name = (j.path || "").split("/").pop();
  if (j.state === "cancelled" || j.state === "idle") { openMsg(""); $("open").disabled = false; return; }
  if (j.state === "ready") { openMsg("Loading " + name + "…"); location.reload(); return; }
  if (j.state === "failed") {
    openMsg("Analysis of " + name + " failed. " + (j.log || "").trim().split("\n").pop(), true);
    $("open").disabled = false;
    return;
  }
  openMsg("Analyzing " + name + "… this takes about as long as a fast pass over the video.");
  openTimer = setTimeout(pollOpen, 1500);
}
async function pollOpen() {
  try { showOpen(await (await fetch("/api/open")).json()); }
  catch (e) { openTimer = setTimeout(pollOpen, 2000); }
}

// ---------- boot ----------
async function boot() {
  document.querySelectorAll(MODE === "serve" ? ".static-only" : ".serve-only")
    .forEach(n => n.classList.add("hidden"));
  if (MODE === "serve") DATA = await (await fetch("/api/chapters")).json();
  for (const c of DATA.chapters) c.thumb = thumbName(c);
  const name = DATA.video.split("/").pop();
  document.title = "vidcut · " + name;
  $("title").textContent = name;
  $("serve-cmd").textContent = 'vidcut serve "' + DATA.video + '"';
  player.src = VIDEO_SRC;
  finalV.src = VIDEO_SRC;
  const s = DATA.settings || {};
  if (s.target) $("target").value = s.target;
  if (s.pad !== undefined) $("pad").value = s.pad;
  if (s.max_speed !== undefined) $("maxspeed").value = s.max_speed;
  $("keepidle").checked = !!s.keep_idle;
  $("fill").checked = !!s.fill;
  $("maskpii").checked = !!s.mask_pii;
  $("maskterms").value = s.mask_terms || "";
  const showMask = () => $("mask-box").classList.toggle("hidden", !$("maskpii").checked);
  $("maskpii").addEventListener("input", showMask);
  showMask();
  for (const id of ["target", "pad", "maxspeed", "keepidle", "fill", "maskpii", "maskterms"]) $(id).addEventListener("input", changed);
  $("render").onclick = startRender;
  if (MODE === "serve") {
    $("open").onclick = () => openVideo(null);
    $("open-toggle").onclick = () => {
      const shown = !$("open-form").classList.toggle("hidden");
      $("open-toggle").setAttribute("aria-expanded", String(shown));
      if (shown) $("open-path").focus();
    };
    $("open-form").onsubmit = e => { e.preventDefault(); const p = $("open-path").value.trim(); if (p) openVideo(p); };
    fetch("/api/open").then(r => r.json()).then(j => { if (j.state === "analyzing") { $("open").disabled = true; showOpen(j); } }).catch(() => {});
  }
  renderRows();
  updateEstimate();
  requestAnimationFrame(tick);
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
