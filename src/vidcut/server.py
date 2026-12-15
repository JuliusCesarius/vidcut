"""Local editor for vidcut: `vidcut serve <video>`.

Serves the chapter editor on 127.0.0.1 only. The page can play each chapter,
mark chapters to keep or drop, add notes, and start a render. Edits are saved
to chapters.json; renders run `vidcut render` in a subprocess.
"""
import json
from vidcut.cli import fmt, overlap
import mimetypes
import os
import re
import subprocess
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from vidcut.ui import page_html

MAX_BODY = 1_000_000
MAX_NOTE = 500
MAX_TITLE = 120
MAX_CUTS = 1000
MAX_TERMS = 5000
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
THUMB_RE = re.compile(r"^(chapter_\d{2,3}|cut_\d{1,9})\.jpg$")


class BadRequest(Exception):
    pass


class Busy(Exception):
    pass


def parse_range(header, size):
    """'bytes=a-b' -> (start, end) inclusive, or None if it can't be served."""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m or (not m.group(1) and not m.group(2)) or size == 0:
        return None
    if not m.group(1):
        start, end = max(0, size - int(m.group(2))), size - 1
    else:
        start = int(m.group(1))
        end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
    if start > end or start >= size:
        return None
    return start, end


def to_seconds(text):
    """'5:00', '300', '4.5m' -> seconds; raises BadRequest."""
    from vidcut.cli import parse_time
    try:
        secs = parse_time(text)
    except (TypeError, ValueError):
        raise BadRequest(f"Can't read time {text!r}. Use 5:00 or 300.")
    if secs <= 0:
        raise BadRequest("Target must be longer than 0 seconds.")
    return secs


def clean_settings(raw):
    if not isinstance(raw, dict):
        raise BadRequest("settings must be an object.")
    s = {}
    target = str(raw.get("target", "5:00")).strip()
    to_seconds(target)
    s["target"] = target
    try:
        s["pad"] = float(raw.get("pad", 0.5))
        s["max_speed"] = float(raw.get("max_speed", 4.0))
    except (TypeError, ValueError):
        raise BadRequest("pad and max_speed must be numbers.")
    if not 0 <= s["pad"] <= 10:
        raise BadRequest("pad must be between 0 and 10 seconds.")
    if not 1 <= s["max_speed"] <= 16:
        raise BadRequest("max_speed must be between 1 and 16.")
    s["keep_idle"] = bool(raw.get("keep_idle", False))
    s["fill"] = bool(raw.get("fill", False))
    s["mask_pii"] = bool(raw.get("mask_pii", False))
    terms = raw.get("mask_terms", "")
    if not isinstance(terms, str) or len(terms) > MAX_TERMS:
        raise BadRequest(f"mask_terms must be text up to {MAX_TERMS} characters.")
    s["mask_terms"] = terms.strip()
    return s


VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}


def clean_cuts(raw, duration):
    """Validate hand-removed spans; returns them sorted with overlaps merged."""
    if not isinstance(raw, list) or len(raw) > MAX_CUTS:
        raise BadRequest(f"cuts must be a list of up to {MAX_CUTS} [start, end] pairs.")
    spans = []
    for item in raw:
        if not (isinstance(item, (list, tuple)) and len(item) == 2
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in item)):
            raise BadRequest("Each cut must be [start, end].")
        s, e = float(item[0]), float(item[1])
        if not 0 <= s < e <= duration + 0.05:
            raise BadRequest("Each cut needs 0 <= start < end <= video length.")
        spans.append([round(s, 3), round(min(e, duration), 3)])
    merged = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1] + 0.001:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return merged


def pick_video():
    """Show the OS file picker on this machine. Returns a path, None if the
    user cancelled; raises BadRequest if no picker is available."""
    if sys.platform == "darwin":
        script = ('POSIX path of (choose file with prompt "Open a video in vidcut" '
                  'of type {"public.movie"})')
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        if r.returncode != 0:
            return None  # cancelled (error -128) or dialog failed
        return r.stdout.strip() or None
    try:
        import tkinter
        from tkinter import filedialog
    except ImportError:
        raise BadRequest("No file picker here. Type the video's path instead.")
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    try:
        path = filedialog.askopenfilename(
            title="Open a video in vidcut",
            filetypes=[("Videos", " ".join("*" + e for e in sorted(VIDEO_EXTS))), ("All files", "*")])
    finally:
        root.destroy()
    return path or None


def check_video_path(raw):
    if not isinstance(raw, str) or not raw.strip():
        raise BadRequest("path must be a file path.")
    path = Path(raw.strip()).expanduser()
    if not path.is_absolute():
        raise BadRequest("Use a full path, like /Users/you/Movies/rec.mp4.")
    if not path.is_file():
        raise BadRequest(f"Can't find {path}.")
    if path.suffix.lower() not in VIDEO_EXTS:
        raise BadRequest(f"Not a video file: {path.name}.")
    return path.resolve()


def make_thumb(video, t, dest):
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video),
                    "-frames:v", "1", "-vf", "scale=480:-2", str(dest)], check=False)


class App:
    def __init__(self, video, out, doppler=None):
        self.doppler = doppler   # Doppler "project/config" holding the API key
        self.lock = threading.Lock()
        self.opening = None  # state of the last "open video" request
        self._set_video(video, out)

    def _set_video(self, video, out):
        self.video = Path(video).resolve()
        self.out = Path(out)
        self.cfile = self.out / "chapters.json"
        self.output = self.video.with_name(f"{self.video.stem}_short.mp4")
        self.job = None

    # --- open another video ---
    def open_status(self):
        with self.lock:
            st = dict(self.opening) if self.opening else {"state": "idle"}
        st["video"] = str(self.video)
        return st

    def open_video(self, payload, picker=pick_video):
        """Switch to another video. Asks the OS picker unless `path` is given.
        Runs `vidcut analyze` first when the video has no chapters.json."""
        if not isinstance(payload, dict):
            raise BadRequest("Body must be a JSON object.")
        with self.lock:
            if self.job and self.job["state"] == "running":
                raise Busy("A render is running. Wait for it before opening another video.")
            if self.opening and self.opening["state"] == "analyzing":
                raise Busy("Another video is still being analyzed.")
        raw = payload.get("path")
        if raw is None:
            raw = picker()
            if raw is None:
                return {"state": "cancelled", "video": str(self.video)}
        video = check_video_path(raw)
        from vidcut.cli import work_dir
        out = work_dir(video)
        with self.lock:
            if self.job and self.job["state"] == "running":
                raise Busy("A render is running. Wait for it before opening another video.")
            if (out / "chapters.json").exists():
                self._set_video(video, out)
                self.opening = {"state": "ready", "path": str(video), "log": ""}
            else:
                self.opening = {"state": "analyzing", "path": str(video), "log": ""}
                cmd = [sys.executable, "-m", "vidcut", "analyze", str(video)]
                threading.Thread(target=self._analyze, args=(cmd, video, out), daemon=True).start()
            return dict(self.opening, video=str(self.video))

    def _analyze(self, cmd, video, out):
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        log = r.stdout.decode("utf-8", "replace")[-4000:]
        with self.lock:
            if r.returncode == 0 and (out / "chapters.json").exists():
                self._set_video(video, out)
                self.opening = {"state": "ready", "path": str(video), "log": log}
            else:
                self.opening = {"state": "failed", "path": str(video), "log": log}

    def load(self):
        return json.loads(self.cfile.read_text())

    def save_edits(self, payload):
        if not isinstance(payload, dict):
            raise BadRequest("Body must be a JSON object.")
        if payload.get("replace"):
            return self.replace_chapters(payload)
        with self.lock:
            data = self.load()
            self._apply(data, payload)
            if "cuts" in payload:
                data["cuts"] = clean_cuts(payload["cuts"], float(data["duration"]))
            if "settings" in payload:
                data["settings"] = clean_settings(payload["settings"])
            self._write(data)
            return data

    def _write(self, data):
        tmp = self.cfile.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.replace(self.cfile)

    @staticmethod
    def _apply(data, payload):
        by_id = {c["id"]: c for c in data["chapters"]}
        for item in payload.get("chapters", []):
            c = by_id.get(item.get("id")) if isinstance(item, dict) else None
            if c is None:
                raise BadRequest(f"Unknown chapter: {item!r}")
            if "keep" in item:
                if not isinstance(item["keep"], bool):
                    raise BadRequest("keep must be true or false.")
                c["keep"] = item["keep"]
            if "title" in item:
                if not isinstance(item["title"], str) or len(item["title"]) > MAX_TITLE:
                    raise BadRequest(f"title must be text up to {MAX_TITLE} characters.")
                c["title"] = item["title"].strip()
            if "speed" in item:
                sp = item["speed"]
                if sp is not None and (isinstance(sp, bool) or not isinstance(sp, (int, float))
                                       or not 0.25 <= sp <= 16):
                    raise BadRequest("speed must be empty (auto) or between 0.25 and 16.")
                c["speed"] = float(sp) if sp is not None else None
            if "note" in item:
                if not isinstance(item["note"], str) or len(item["note"]) > MAX_NOTE:
                    raise BadRequest(f"note must be text up to {MAX_NOTE} characters.")
                c["note"] = item["note"]

    def replace_chapters(self, payload):
        """Swap in a new chapter list (after a trim or split). Chapters are
        renumbered by start time; new ones get a thumbnail."""
        items = payload.get("chapters")
        if not isinstance(items, list) or not items:
            raise BadRequest("chapters must be a non-empty list.")
        with self.lock:
            data = self.load()
            dur = float(data["duration"])
            rows = []
            for it in items:
                if not isinstance(it, dict):
                    raise BadRequest("Each chapter must be an object.")
                try:
                    s, e = float(it["start"]), float(it["end"])
                except (KeyError, TypeError, ValueError):
                    raise BadRequest("start and end must be numbers.")
                if not (0 <= s and e <= dur + 0.05 and e - s >= 0.5):
                    raise BadRequest("Each chapter needs 0 <= start < end <= video length, 0.5 s or longer.")
                thumb = it.get("thumb")
                if thumb is not None and (not isinstance(thumb, str) or not THUMB_RE.match(thumb)):
                    raise BadRequest("Bad thumbnail name.")
                rows.append({"start": round(s, 3), "end": round(min(e, dur), 3),
                             "keep": it.get("keep", True), "title": it.get("title", ""),
                             "note": it.get("note", ""), "speed": it.get("speed"), "thumb": thumb})
            rows.sort(key=lambda r: r["start"])
            for a, b in zip(rows, rows[1:]):
                if b["start"] < a["end"] - 0.001:
                    raise BadRequest("Chapters can't overlap.")
            # reuse the per-field checks
            probe = {"chapters": [{"id": i, **{k: r[k] for k in ("keep", "title", "note", "speed")}}
                                  for i, r in enumerate(rows)]}
            check = {"chapters": [{"id": i} for i in range(len(rows))]}
            self._apply(check, probe)
            thumbs = self.out / "thumbs"
            chapters = []
            for i, r in enumerate(rows, 1):
                if not r["thumb"] or not (thumbs / r["thumb"]).exists():
                    mid = (r["start"] + r["end"]) / 2
                    name = f"cut_{int(round(mid * 1000))}.jpg"
                    if not (thumbs / name).exists():
                        make_thumb(self.video, mid, thumbs / name)
                    r["thumb"] = name
                length = r["end"] - r["start"]
                idle = overlap(r["start"], r["end"], data.get("idle", []))
                chapters.append({"id": i, "start": r["start"], "end": r["end"], "length": fmt(length),
                                 "idle_pct": round(100 * idle / length), "keep": r["keep"],
                                 "title": r["title"].strip(), "note": r["note"], "speed": r["speed"],
                                 "thumb": r["thumb"]})
            data["chapters"] = chapters
            self._write(data)
            return data

    def job_status(self):
        with self.lock:
            job = dict(self.job) if self.job else {"state": "idle"}
        job.pop("proc", None)
        job["has_output"] = self.output.exists()
        return job

    def start_render(self, raw):
        settings = clean_settings(raw)
        with self.lock:
            if self.job and self.job["state"] == "running":
                raise Busy("A render is already running.")
            if self.opening and self.opening["state"] == "analyzing":
                raise Busy("Another video is being analyzed. Wait for it to finish.")
            data = self.load()
            data["settings"] = settings
            self.cfile.write_text(json.dumps(data, indent=2))
            if not any(c["keep"] for c in data["chapters"]):
                raise BadRequest("Every chapter is dropped, nothing to render.")
            cmd = [sys.executable, "-m", "vidcut", "render", str(self.video),
                   "--target", str(to_seconds(settings["target"])),
                   "--chapters", str(self.cfile),
                   "--pad", str(settings["pad"]),
                   "--max-speed", str(settings["max_speed"]),
                   "-o", str(self.output)]
            if settings["mask_pii"]:
                cmd += ["--mask-pii", "--mask-terms=" + settings["mask_terms"]]
                if self.doppler:
                    cmd.append("--doppler=" + self.doppler)
            if settings["fill"]:
                cmd.append("--fill")
            if settings["keep_idle"]:
                cmd.append("--keep-idle")
            self.job = {"state": "running", "log": "", "done_secs": 0.0,
                        "final_secs": None, "output": str(self.output)}
            threading.Thread(target=self._run, args=(cmd,), daemon=True).start()
            return dict(self.job)

    def _run(self, cmd):
        with self.lock:
            job = self.job  # keep a handle: opening another video replaces self.job
        env = dict(os.environ, PYTHONUNBUFFERED="1")
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        buf = ""
        while True:
            chunk = proc.stdout.read1(4096) if hasattr(proc.stdout, "read1") else proc.stdout.read(4096)
            if not chunk:
                break
            buf = (buf + chunk.decode("utf-8", "replace"))[-8000:]
            times = re.findall(r"time=(\d+):(\d+):([\d.]+)", buf)
            final = re.search(r"final about (\d+):(\d+)", buf)
            stage = re.findall(r"(Masking: [^\r\n]*)[\r\n]", buf)
            with self.lock:
                job["log"] = buf[-4000:]
                if stage:
                    job["stage"] = stage[-1]
                if times:
                    h, m, s = times[-1]
                    job["done_secs"] = int(h) * 3600 + int(m) * 60 + float(s)
                if final:
                    job["final_secs"] = int(final.group(1)) * 60 + int(final.group(2))
        code = proc.wait()
        with self.lock:
            job["state"] = "done" if code == 0 else "failed"
            job["log"] = buf[-4000:]


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = "vidcut"

        def log_message(self, *args):
            pass

        # --- guards ---
        def _host_ok(self):
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            return host in LOCAL_HOSTS

        def _origin_ok(self):
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            o = urlparse(origin)
            return o.scheme == "http" and o.hostname in LOCAL_HOSTS and \
                o.netloc == self.headers.get("Host")

        def _guard(self, write=False):
            if not self._host_ok() or (write and not self._origin_ok()):
                self._json({"error": "Forbidden"}, 403)
                return False
            return True

        # --- responses ---
        def _json(self, obj, status=200):
            body = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _html(self, text):
            body = text.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _file(self, path):
            if not path.is_file():
                return self._json({"error": "Not found"}, 404)
            size = path.stat().st_size
            ctype = mimetypes.guess_type(path.name.lower())[0] or "application/octet-stream"
            rng = self.headers.get("Range")
            start, end, status = 0, size - 1, 200
            if rng:
                r = parse_range(rng, size)
                if r is None:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                (start, end), status = r, 206
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Cache-Control", "no-store")
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            try:
                with open(path, "rb") as f:
                    f.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = f.read(min(256 * 1024, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _body(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise BadRequest("Bad Content-Length.")
            if n > MAX_BODY:
                raise BadRequest("Body too large.")
            try:
                return json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                raise BadRequest("Body is not valid JSON.")

        # --- routes ---
        def do_GET(self):
            if not self._guard():
                return
            path = urlparse(self.path).path
            if path == "/":
                return self._html(page_html(None, mode="serve"))
            if path == "/api/chapters":
                return self._json(app.load())
            if path == "/api/render":
                return self._json(app.job_status())
            if path == "/api/open":
                return self._json(app.open_status())
            if path == "/video":
                return self._file(app.video)
            if path == "/output":
                return self._file(app.output)
            if path.startswith("/thumbs/"):
                name = path[len("/thumbs/"):]
                if THUMB_RE.match(name):
                    return self._file(app.out / "thumbs" / name)
            self._json({"error": "Not found"}, 404)

        def do_PUT(self):
            if not self._guard(write=True):
                return
            if urlparse(self.path).path != "/api/chapters":
                return self._json({"error": "Not found"}, 404)
            try:
                self._json(app.save_edits(self._body()))
            except BadRequest as e:
                self._json({"error": str(e)}, 400)

        def do_POST(self):
            if not self._guard(write=True):
                return
            path = urlparse(self.path).path
            if path == "/api/open":
                try:
                    return self._json(app.open_video(self._body()))
                except BadRequest as e:
                    return self._json({"error": str(e)}, 400)
                except Busy as e:
                    return self._json({"error": str(e)}, 409)
            if path != "/api/render":
                return self._json({"error": "Not found"}, 404)
            try:
                self._json(app.start_render(self._body()), 202)
            except BadRequest as e:
                self._json({"error": str(e)}, 400)
            except Busy as e:
                self._json({"error": str(e)}, 409)

    return Handler


def make_server(video, out, port=8765, doppler=None):
    app = App(video, out, doppler)
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(app)), app


def serve(video, out, port=8765, open_browser=True, doppler=None):
    try:
        httpd, _app = make_server(video, out, port, doppler)
    except OSError as e:
        sys.exit(f"Can't use port {port}: {e.strerror}. Try --port {port + 1}.")
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    print(f"vidcut editor: {url}\nEdits save to {Path(out) / 'chapters.json'}. Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.3, webbrowser.open, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()
