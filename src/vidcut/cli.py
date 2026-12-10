#!/usr/bin/env python3
"""vidcut: shorten a silent screen recording to a target length.

Step 1, analyze: finds chapters (big screen changes) and idle stretches
(nothing moves), writes chapters.json, thumbnails and a preview page.

    python3 vidcut.py analyze recording.mp4

Step 2, render: drops the chapters you mark, cuts the idle stretches,
then speeds up what is left so it fits the target length.

    python3 vidcut.py render recording.mp4 --target 5:00 --drop 3,6

Needs only ffmpeg (brew install ffmpeg) and Python 3.9+.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


# ---------- helpers ----------

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def duration_of(video):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(video)])
    if out.returncode != 0:
        sys.exit(f"Can't read {video}: {out.stderr.strip()}")
    return float(out.stdout.strip())


def parse_time(text):
    """'5:00', '300', '1:02:30' or '4.5m' -> seconds."""
    text = str(text).strip().lower()
    if text.endswith("m"):
        return float(text[:-1]) * 60
    if text.endswith("s"):
        return float(text[:-1])
    secs = 0.0
    for part in text.split(":"):
        secs = secs * 60 + float(part)
    return secs


def fmt(secs):
    secs = int(round(secs))
    return f"{secs // 60}:{secs % 60:02d}"


def work_dir(video):
    d = Path(video).with_suffix("")
    d = d.parent / f"{d.name}_vidcut"
    d.mkdir(exist_ok=True)
    return d


# ---------- detection ----------

def scene_scores(video, threshold):
    """Times where the picture changes a lot, with how big the change is."""
    out = run(["ffmpeg", "-hide_banner", "-i", str(video), "-an",
               "-vf", f"scale=640:-2,select='gt(scene,{threshold})',"
                      "metadata=print:file=-",
               "-f", "null", "-"])
    hits, t = [], None
    for line in out.stdout.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
        m = re.search(r"lavfi.scene_score=([\d.]+)", line)
        if m and t is not None:
            hits.append((t, float(m.group(1))))
    return hits


def idle_spans(video, min_idle, noise):
    """Stretches where the screen does not change."""
    out = run(["ffmpeg", "-hide_banner", "-i", str(video), "-an",
               "-vf", f"scale=640:-2,freezedetect=n={noise}:d={min_idle}",
               "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", out.stderr)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", out.stderr)]
    total = duration_of(video)
    spans = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else total
        spans.append((s, e))
    return spans


def pick_boundaries(hits, total, min_len, max_chapters):
    """Keep the biggest changes, at least min_len seconds apart."""
    chosen = []
    for t, _score in sorted(hits, key=lambda h: -h[1]):
        if t < min_len or total - t < min_len:
            continue
        if all(abs(t - c) >= min_len for c in chosen):
            chosen.append(t)
        if len(chosen) >= max_chapters - 1:
            break
    return sorted(chosen)


def overlap(a0, a1, spans):
    return sum(max(0.0, min(a1, e) - max(a0, s)) for s, e in spans)


# ---------- commands ----------

def cmd_analyze(args):
    video = Path(args.video)
    total = duration_of(video)
    out = work_dir(video)
    print(f"Analyzing {video.name} ({fmt(total)})...")

    hits = scene_scores(video, args.sensitivity)
    bounds = pick_boundaries(hits, total, args.min_chapter, args.max_chapters)
    idle = idle_spans(video, args.min_idle, args.noise)

    edges = [0.0] + bounds + [total]
    thumbs = out / "thumbs"
    thumbs.mkdir(exist_ok=True)
    chapters = []
    for i in range(len(edges) - 1):
        s, e = edges[i], edges[i + 1]
        cid = i + 1
        thumb = thumbs / f"chapter_{cid:02d}.jpg"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{s + min(2, (e - s) / 2):.2f}",
             "-i", str(video), "-frames:v", "1", "-vf", "scale=480:-2", str(thumb)])
        idle_secs = overlap(s, e, idle)
        chapters.append({
            "id": cid,
            "start": round(s, 2),
            "end": round(e, 2),
            "length": fmt(e - s),
            "idle_pct": round(100 * idle_secs / (e - s)),
            "keep": True,
            "note": "",
        })

    data = {"video": str(video.resolve()), "duration": round(total, 2),
            "chapters": chapters,
            "idle": [[round(s, 2), round(e, 2)] for s, e in idle]}
    (out / "chapters.json").write_text(json.dumps(data, indent=2))
    write_preview(out, data)

    idle_total = sum(e - s for s, e in idle)
    print(f"\n{len(chapters)} chapters, {fmt(idle_total)} of idle screen found.\n")
    print(f"{'#':>3}  {'start':>6}  {'end':>6}  {'length':>6}  idle")
    for c in chapters:
        print(f"{c['id']:>3}  {fmt(c['start']):>6}  {fmt(c['end']):>6}  "
              f"{c['length']:>6}  {c['idle_pct']}%")
    print(f"\nPreview: {out / 'preview.html'}")
    print(f"Edit:    {out / 'chapters.json'}  (set \"keep\": false to drop)")
    print("Or pass --drop 2,5 to the render step.")


PREVIEW_CSS = """
/* DashOne Daily Brew design system (operator surfaces): dark-first, Daily Brew Blue. */
:root{
  --blue-500:#1a5cff; --surface-page:#0a0a0a; --surface-card:#141414; --surface-sunken:#1f1f1f;
  --chrome:#000000; --text:#f5f7fb; --text-muted:#a3acbf; --border:#262626;
  --focus-ring:0 0 0 3px rgba(26,92,255,0.40);
  --font-sans:"Hanken Grotesk",-apple-system,system-ui,sans-serif;
  --font-display:"Fraunces",Georgia,serif;
  --font-mono:"JetBrains Mono",ui-monospace,Menlo,monospace;
  --radius-sm:8px; --radius-lg:16px; --radius-xl:20px; --radius-pill:999px;
  --shadow-sm:0 2px 8px rgba(20,20,20,0.08);
  --dur-fast:120ms; --dur-base:200ms; --ease:cubic-bezier(0.4,0,0.2,1);
}
*{box-sizing:border-box}
body{margin:0;background:var(--surface-page);color:var(--text);font-family:var(--font-sans);
  font-size:15px;line-height:1.5}
header{background:var(--chrome);border-bottom:1px solid var(--border);padding:20px 32px}
h1{font-family:var(--font-display);font-weight:600;font-size:24px;margin:0;word-break:break-all}
header p{margin:4px 0 0;color:var(--text-muted);font-size:14px}
main{padding:24px 32px}
.card{background:var(--surface-card);border:1px solid var(--border);border-radius:var(--radius-xl);
  box-shadow:var(--shadow-sm);overflow:hidden;display:inline-block;max-width:100%}
table{border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{padding:10px 18px;text-align:right;border-bottom:1px solid var(--border);vertical-align:middle}
th{background:var(--surface-sunken);color:var(--text-muted);font-weight:600;font-size:13px;
  text-transform:uppercase;letter-spacing:.04em}
td.num{font-family:var(--font-mono);font-size:14px}
tr:last-child td{border-bottom:0}
th:last-child,td:last-child{text-align:center}
.badge{display:inline-block;min-width:52px;text-align:center;padding:2px 10px;
  border-radius:var(--radius-pill);font-family:var(--font-mono);font-size:13px;
  background:var(--surface-sunken);color:var(--text-muted)}
.badge.high{background:rgba(26,92,255,0.18);color:#8fb0ff}
.thumb{display:block;margin:auto;padding:0;border:1px solid var(--border);background:none;
  border-radius:var(--radius-sm);cursor:zoom-in;min-width:44px;min-height:44px;
  transition:transform var(--dur-fast) var(--ease),box-shadow var(--dur-fast) var(--ease)}
.thumb img{height:96px;display:block;border-radius:var(--radius-sm)}
.thumb:hover{box-shadow:0 0 0 1px var(--blue-500)}
.thumb:active{transform:scale(0.97)}
button:focus{outline:none} button:focus-visible{box-shadow:var(--focus-ring)}
#box{position:fixed;inset:0;background:rgba(0,0,0,0.85);display:none;align-items:center;
  justify-content:center;cursor:zoom-out;z-index:10}
#box.on{display:flex}
#box img{max-width:94vw;max-height:94vh;border-radius:var(--radius-lg)}
#close{position:fixed;top:16px;right:16px;width:44px;height:44px;border-radius:var(--radius-pill);
  border:1px solid var(--border);background:var(--surface-card);color:var(--text);font-size:22px;
  cursor:pointer}
@media (prefers-reduced-motion:reduce){*{transition:none!important}.thumb:active{transform:none}}
"""


def write_preview(out, data):
    from html import escape
    name = escape(Path(data["video"]).name)
    rows = "".join(
        f"<tr><td class='num'>{c['id']}</td><td class='num'>{fmt(c['start'])}</td>"
        f"<td class='num'>{fmt(c['end'])}</td><td class='num'>{c['length']}</td>"
        f"<td><span class='badge{' high' if c['idle_pct'] >= 60 else ''}'>{c['idle_pct']}%</span></td>"
        f"<td><button class='thumb' type='button' aria-label='Enlarge chapter {c['id']}'>"
        f"<img src='thumbs/chapter_{c['id']:02d}.jpg' alt='Chapter {c['id']} thumbnail'></button></td></tr>"
        for c in data["chapters"])
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Chapters of {name}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces:wght@600&family=Hanken+Grotesk:wght@400;600&family=JetBrains+Mono&display=swap">
<style>{PREVIEW_CSS}</style></head><body>
<header><h1>Chapters of {name}</h1>
<p>{len(data["chapters"])} chapters, {fmt(data["duration"])} total. Click a thumbnail to see it full size.</p></header>
<main><div class="card"><table><thead><tr><th>#</th><th>Start</th><th>End</th><th>Length</th>
<th>Idle</th><th>Thumbnail</th></tr></thead><tbody>{rows}</tbody></table></div></main>
<div id="box" role="dialog" aria-modal="true" aria-label="Full size thumbnail">
<button id="close" type="button" aria-label="Close">&times;</button><img alt=""></div>
<script>
const box = document.getElementById("box"), big = box.querySelector("img"),
      close = document.getElementById("close");
let last = null;
function hide() {{ box.classList.remove("on"); if (last) last.focus(); }}
document.querySelectorAll(".thumb").forEach(b => b.onclick = () => {{
  const img = b.querySelector("img"); big.src = img.src; big.alt = img.alt;
  last = b; box.classList.add("on"); close.focus(); }});
box.onclick = hide;
document.onkeydown = e => {{ if (e.key === "Escape" && box.classList.contains("on")) hide(); }};
</script></body></html>"""
    (out / "preview.html").write_text(html)


def subtract(segments, spans, pad):
    """Remove idle spans from segments, leaving `pad` seconds of each."""
    result = []
    for s, e in segments:
        pieces = [(s, e)]
        for fs, fe in spans:
            cut0, cut1 = fs + pad, fe - pad
            if cut1 <= cut0:
                continue
            nxt = []
            for a, b in pieces:
                if cut1 <= a or cut0 >= b:
                    nxt.append((a, b))
                    continue
                if cut0 > a:
                    nxt.append((a, cut0))
                if cut1 < b:
                    nxt.append((cut1, b))
            pieces = nxt
        result.extend(p for p in pieces if p[1] - p[0] > 0.1)
    return result


def cmd_render(args):
    video = Path(args.video)
    out = work_dir(video)
    cfile = Path(args.chapters) if args.chapters else out / "chapters.json"
    if not cfile.exists():
        sys.exit("No chapters.json yet. Run the analyze step first.")
    data = json.loads(cfile.read_text())

    drop = {int(x) for x in args.drop.split(",") if x.strip()} if args.drop else set()
    kept = [(c["start"], c["end"]) for c in data["chapters"]
            if c["keep"] and c["id"] not in drop]
    if not kept:
        sys.exit("Every chapter is dropped, nothing to render.")

    segments = kept if args.keep_idle else subtract(kept, data["idle"], args.pad)
    content = sum(e - s for s, e in segments)
    target = parse_time(args.target)
    speed = max(1.0, content / target)
    if speed > args.max_speed:
        print(f"Warning: needs {speed:.1f}x to fit, capped at {args.max_speed}x. "
              "Drop more chapters to reach the target.")
        speed = args.max_speed

    print(f"Original {fmt(data['duration'])}, after cuts {fmt(content)}, "
          f"speed {speed:.2f}x, final about {fmt(content / speed)}.")

    # One pass, low memory: keep frames inside the segments, renumber them,
    # and drop frames to speed up instead of re-timing every segment.
    keep = "+".join(f"between(t,{s:.3f},{e:.3f})" for s, e in segments)
    src_fps = args.fps * speed
    graph = (f"[0:v]fps={src_fps:.4f},select='{keep}',"
             f"setpts=N/({src_fps:.4f}*TB)/{speed:.4f},fps={args.fps}[out]")

    script = out / "filter.txt"
    script.write_text(graph)
    dest = Path(args.output) if args.output else video.with_name(f"{video.stem}_short.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-stats", "-i", str(video),
           "-/filter_complex", str(script), "-map", "[out]", "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)]
    if subprocess.run(cmd).returncode != 0:
        sys.exit("ffmpeg failed.")
    print(f"Done: {dest} ({fmt(duration_of(dest))})")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="find chapters and idle stretches")
    a.add_argument("video")
    a.add_argument("--min-chapter", type=float, default=30,
                   help="shortest chapter, seconds (default 30)")
    a.add_argument("--max-chapters", type=int, default=15)
    a.add_argument("--sensitivity", type=float, default=0.15,
                   help="scene change threshold, lower finds more (default 0.15)")
    a.add_argument("--min-idle", type=float, default=2,
                   help="idle stretch must last this many seconds (default 2)")
    a.add_argument("--noise", type=float, default=0.003,
                   help="how much change still counts as idle (default 0.003)")
    a.set_defaults(func=cmd_analyze)

    r = sub.add_parser("render", help="cut, speed up and export")
    r.add_argument("video")
    r.add_argument("--target", required=True, help="final length, e.g. 5:00 or 300")
    r.add_argument("--drop", help="chapter numbers to remove, e.g. 2,5")
    r.add_argument("--chapters", help="path to an edited chapters.json")
    r.add_argument("--pad", type=float, default=0.5,
                   help="seconds of each idle stretch to keep (default 0.5)")
    r.add_argument("--keep-idle", action="store_true", help="don't cut idle stretches")
    r.add_argument("--max-speed", type=float, default=4.0)
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("-o", "--output")
    r.set_defaults(func=cmd_render)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
