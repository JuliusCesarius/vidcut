#!/usr/bin/env python3
"""vidcut: shorten a silent screen recording to a target length.

Step 1, analyze: finds chapters (big screen changes) and idle stretches
(nothing moves), writes chapters.json, thumbnails and a preview page.

    python3 vidcut.py analyze recording.mp4

Step 2, render: drops the chapters you mark, cuts the idle stretches,
then speeds up what is left so it fits the target length.

    python3 vidcut.py render recording.mp4 --target 5:00 --drop 3,6

Or edit in the browser: play chapters, keep or drop them, add notes and render.

    vidcut serve recording.mp4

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
            "thumb": thumb.name,
            "id": cid,
            "start": round(s, 2),
            "end": round(e, 2),
            "length": fmt(e - s),
            "idle_pct": round(100 * idle_secs / (e - s)),
            "title": "",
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


def write_preview(out, data):
    from vidcut.ui import page_html
    (out / "preview.html").write_text(page_html(data, mode="static"))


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


def fill_pieces(chapters, pieces, cuts, deficit):
    """Grow kept pieces into the idle time around them to add `deficit` output
    seconds. Every gap gives an equal share, limited by its own length. A gap
    after a block is taken from its start (hold on the result); the gap before
    a chapter's first block is taken from its end. Hand cuts stay out."""
    gaps = []  # (chapter index, start, end, speed, has a block before it)
    for i, c in enumerate(chapters):
        if not c["keep"]:
            continue
        mine = [(s, e) for s, e, _, j in pieces if j == i]
        for a, b in subtract(subtract([(c["start"], c["end"])], cuts, 0), mine, 0):
            before = any(abs(e - a) < 0.001 for _, e in mine)
            gaps.append((i, a, b, c.get("speed") or None, before))
    caps = sorted((b - a) / (sp or 1.0) for _, a, b, sp, _ in gaps)
    level, left = 0.0, deficit
    for n, cap in enumerate(caps):
        step = (cap - level) * (len(caps) - n)
        if step >= left:
            level += left / (len(caps) - n)
            break
        level, left = cap, left - step
    out = list(pieces)
    for i, a, b, sp, before in gaps:
        take = min(b - a, level * (sp or 1.0))
        if take > 0.01:
            out.append((a, a + take, sp, i) if before else (b - take, b, sp, i))
    merged = []
    for s, e, sp, i in sorted(out, key=lambda p: p[0]):
        if merged and merged[-1][3] == i and s <= merged[-1][1] + 0.001:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e, sp, i])
    return [tuple(p) for p in merged]


def plan_cut(chapters, idle, pad, keep_idle, target, max_speed, cuts=(), fill=False):
    """Kept segments as (start, end, speed).

    `cuts` are (start, end) source spans removed by hand.
    A chapter with its own "speed" keeps it. The rest share one auto speed,
    at least 1x and at most max_speed, picked so the output fits target.
    Returns (segments, auto_speed, needed_speed, final_seconds).
    """
    pieces = []  # (start, end, own speed or None, chapter index)
    for i, c in enumerate(chapters):
        if not c["keep"]:
            continue
        rng = [(c["start"], c["end"])]
        kept = rng if keep_idle else subtract(rng, idle, pad)
        for s, e in (subtract(kept, cuts, 0) if cuts else kept):
            pieces.append((s, e, c.get("speed") or None, i))
    if fill:
        short = target - sum((e - s) / (sp or 1.0) for s, e, sp, _ in pieces)
        if short > 0.05:
            pieces = fill_pieces(chapters, pieces, cuts, short)
    fixed_out = sum((e - s) / sp for s, e, sp, _ in pieces if sp)
    auto_content = sum(e - s for s, e, sp, _ in pieces if not sp)
    needed = 1.0
    if auto_content > 0:
        room = target - fixed_out
        needed = max(1.0, auto_content / room) if room > 0 else float("inf")
    auto = min(needed, max_speed)
    segs = [(s, e, sp or auto) for s, e, sp, _ in pieces]
    final = sum((e - s) / sp for s, e, sp in segs)
    return segs, auto, needed, final


def cmd_render(args):
    video = Path(args.video)
    out = work_dir(video)
    cfile = Path(args.chapters) if args.chapters else out / "chapters.json"
    if not cfile.exists():
        sys.exit("No chapters.json yet. Run the analyze step first.")
    data = json.loads(cfile.read_text())

    drop = {int(x) for x in args.drop.split(",") if x.strip()} if args.drop else set()
    chapters = [c for c in data["chapters"] if c["keep"] and c["id"] not in drop]
    if not chapters:
        sys.exit("Every chapter is dropped, nothing to render.")

    segs, speed, needed, final = plan_cut(chapters, data["idle"], args.pad, args.keep_idle,
                                          parse_time(args.target), args.max_speed, data.get("cuts", []), args.fill)
    if not segs:
        sys.exit("Everything is cut, nothing to render.")
    content = sum(e - s for s, e, _ in segs)
    if needed > args.max_speed:
        print(f"Warning: needs {needed:.1f}x to fit, capped at {args.max_speed}x. "
              "Drop more chapters to reach the target.")
    fixed = sum(1 for c in chapters if c.get("speed"))
    extra = f" ({fixed} chapter{'' if fixed == 1 else 's'} with their own speed)" if fixed else ""
    print(f"Original {fmt(data['duration'])}, after cuts {fmt(content)}, "
          f"speed {speed:.2f}x{extra}, final about {fmt(final)}.")

    # One pass: keep frames inside the segments, give each frame its output
    # time (segment offset + time into segment / segment speed), then resample
    # to a constant frame rate, which drops or repeats frames as needed.
    keep = "+".join(f"gte(t,{s:.3f})*lt(t,{e:.3f})" for s, e, _ in segs)
    terms, off = [], 0.0
    for s, e, sp in segs:
        terms.append(f"gte(T,{s:.3f})*lt(T,{e:.3f})*({off:.4f}+(T-{s:.3f})/{sp:.4f})")
        off += (e - s) / sp
    graph = (f"[0:v]select='{keep}',setpts='({'+'.join(terms)})/TB',"
             f"fps={args.fps}[out]")

    script = out / "filter.txt"
    script.write_text(graph)
    dest = Path(args.output) if args.output else video.with_name(f"{video.stem}_short.mp4")
    target_file = dest
    if args.mask_pii:
        from vidcut.redact import MaskError, ask_claude, make_client, mask_video, preflight, split_terms
        try:
            preflight(args.doppler)
        except MaskError as e:
            sys.exit(f"Masking failed: {e}")
        # render to a private file first; only the masked copy reaches `dest`
        target_file = out / "unmasked.mp4"
        dest.unlink(missing_ok=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-stats", "-i", str(video),
           "-/filter_complex", str(script), "-map", "[out]", "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target_file)]
    try:
        if subprocess.run(cmd).returncode != 0:
            sys.exit("ffmpeg failed.")
        if args.mask_pii:
            try:
                client = make_client(args.doppler)
                print(mask_video(target_file, dest, split_terms(args.mask_terms),
                                 find_names=lambda lines: ask_claude(lines, client)))
            except MaskError as e:
                sys.exit(f"Masking failed: {e}")
    finally:
        if args.mask_pii:
            target_file.unlink(missing_ok=True)
    print(f"Done: {dest} ({fmt(duration_of(dest))})")


def cmd_serve(args):
    from vidcut.server import serve
    video = Path(args.video)
    if not video.is_file():
        sys.exit(f"Can't find {video}.")
    out = work_dir(video)
    if not (out / "chapters.json").exists():
        sys.exit(f"No chapters.json yet. Run first: vidcut analyze \"{video}\"")
    serve(video, out, args.port, open_browser=not args.no_open, doppler=args.doppler)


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
    r.add_argument("--fill", action="store_true",
                   help="if the cut is shorter than --target, keep idle time around blocks to reach it")
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("--mask-pii", action="store_true",
                   help="cover phones, emails, numbers and names (macOS; sends on-screen text to Claude)")
    r.add_argument("--mask-terms", default="", help="extra words to cover, comma separated")
    r.add_argument("--doppler", metavar="PROJECT/CONFIG",
                   help="read ANTHROPIC_API_KEY for --mask-pii from Doppler")
    r.add_argument("-o", "--output")
    r.set_defaults(func=cmd_render)

    v = sub.add_parser("serve", help="edit chapters and render from the browser")
    v.add_argument("video")
    v.add_argument("--port", type=int, default=8765, help="local port (default 8765)")
    v.add_argument("--doppler", metavar="PROJECT/CONFIG",
                   help="read ANTHROPIC_API_KEY for masked renders from Doppler")
    v.add_argument("--no-open", action="store_true", help="don't open the browser")
    v.set_defaults(func=cmd_serve)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
