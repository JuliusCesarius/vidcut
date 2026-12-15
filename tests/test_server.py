import http.client
import json
import threading

import pytest

from vidcut.server import Busy, make_server, parse_range
from vidcut.ui import page_html


@pytest.fixture
def server(tmp_path):
    video = tmp_path / "rec.mp4"
    video.write_bytes(bytes(range(256)) * 4)  # 1024 bytes, content is enough for range tests
    out = tmp_path / "rec_vidcut"
    (out / "thumbs").mkdir(parents=True)
    (out / "thumbs" / "chapter_01.jpg").write_bytes(b"jpg")
    data = {"video": str(video), "duration": 60.0, "idle": [[20.0, 40.0]],
            "chapters": [
                {"id": 1, "start": 0.0, "end": 30.0, "length": "0:30", "idle_pct": 33, "keep": True, "note": ""},
                {"id": 2, "start": 30.0, "end": 60.0, "length": "0:30", "idle_pct": 33, "keep": True, "note": ""}]}
    (out / "chapters.json").write_text(json.dumps(data))
    httpd, app = make_server(video, out, port=0)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield httpd.server_address[1], app
    httpd.shutdown()
    httpd.server_close()


def request(port, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    payload = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json"} if payload else {}
    h.update(headers or {})
    conn.request(method, path, body=payload, headers=h)
    r = conn.getresponse()
    return r.status, dict(r.getheaders()), r.read()


def test_parse_range():
    assert parse_range("bytes=0-99", 1000) == (0, 99)
    assert parse_range("bytes=900-", 1000) == (900, 999)
    assert parse_range("bytes=-100", 1000) == (900, 999)
    assert parse_range("bytes=0-5000", 1000) == (0, 999)
    assert parse_range("bytes=2000-", 1000) is None
    assert parse_range("bytes=-", 1000) is None
    assert parse_range("items=0-1", 1000) is None


def test_page_and_chapters(server):
    port, _ = server
    status, _, body = request(port, "GET", "/")
    assert status == 200 and b'const MODE = "serve"' in body
    status, _, body = request(port, "GET", "/api/chapters")
    assert status == 200 and len(json.loads(body)["chapters"]) == 2


def test_video_range(server):
    port, _ = server
    status, headers, body = request(port, "GET", "/video", headers={"Range": "bytes=10-19"})
    assert status == 206
    assert headers["Content-Range"] == "bytes 10-19/1024"
    assert body == bytes(range(10, 20))


def test_save_edits(server):
    port, app = server
    status, _, _ = request(port, "PUT", "/api/chapters", {
        "chapters": [{"id": 2, "keep": False, "note": "boring"}],
        "settings": {"target": "0:30", "pad": 1, "max_speed": 3, "keep_idle": False}})
    assert status == 200
    saved = app.load()
    assert saved["chapters"][1] == {**saved["chapters"][1], "keep": False, "note": "boring"}
    assert saved["chapters"][1]["start"] == 30.0  # timing can't be edited
    assert saved["settings"]["target"] == "0:30"


@pytest.mark.parametrize("body", [
    {"chapters": [{"id": 9, "keep": False}]},
    {"chapters": [{"id": 1, "keep": "no"}]},
    {"chapters": [{"id": 1, "note": "x" * 501}]},
    {"settings": {"target": "soon"}},
])
def test_save_rejects_bad_input(server, body):
    port, _ = server
    status, _, _ = request(port, "PUT", "/api/chapters", body)
    assert status == 400


def test_blocks_other_origins_and_hosts(server):
    port, _ = server
    status, _, _ = request(port, "PUT", "/api/chapters", {"chapters": []},
                           headers={"Origin": "https://evil.example"})
    assert status == 403
    status, _, _ = request(port, "GET", "/api/chapters", headers={"Host": "evil.example"})
    assert status == 403
    status, _, _ = request(port, "PUT", "/api/chapters", {"chapters": []},
                           headers={"Origin": f"http://127.0.0.1:{port}"})
    assert status == 200


def test_thumb_paths_are_restricted(server):
    port, _ = server
    assert request(port, "GET", "/thumbs/chapter_01.jpg")[0] == 200
    assert request(port, "GET", "/thumbs/../chapters.json")[0] == 404


def test_render_refuses_when_all_dropped(server):
    port, _ = server
    request(port, "PUT", "/api/chapters", {"chapters": [{"id": 1, "keep": False}, {"id": 2, "keep": False}]})
    status, _, body = request(port, "POST", "/api/render", {"target": "0:30"})
    assert status == 400 and b"nothing to render" in body


def test_static_page_points_at_sibling_video():
    html = page_html({"video": "/x/My Rec.MP4", "duration": 1, "chapters": [], "idle": []})
    assert 'const VIDEO_SRC = "../My%20Rec.MP4"' in html
    assert 'const MODE = "static"' in html


def test_save_title(server):
    port, app = server
    status, _, _ = request(port, "PUT", "/api/chapters", {"chapters": [{"id": 1, "title": "  Intro  "}]})
    assert status == 200
    assert app.load()["chapters"][0]["title"] == "Intro"
    status, _, _ = request(port, "PUT", "/api/chapters", {"chapters": [{"id": 1, "title": "x" * 121}]})
    assert status == 400


def test_save_speed(server):
    port, app = server
    put = lambda body: request(port, "PUT", "/api/chapters", body)[0]
    assert put({"chapters": [{"id": 1, "speed": 2}]}) == 200
    assert app.load()["chapters"][0]["speed"] == 2.0
    assert put({"chapters": [{"id": 1, "speed": None}]}) == 200
    assert app.load()["chapters"][0]["speed"] is None
    assert put({"chapters": [{"id": 1, "speed": 40}]}) == 400
    assert put({"chapters": [{"id": 1, "speed": "fast"}]}) == 400


def test_replace_splits_and_trims(server, monkeypatch):
    port, app = server
    made = []
    monkeypatch.setattr("vidcut.server.make_thumb", lambda video, t, dest: made.append(round(t, 1)))
    body = {"replace": True, "chapters": [
        {"start": 0.0, "end": 12.0, "keep": True, "title": "A", "note": "", "speed": None, "thumb": "chapter_01.jpg"},
        {"start": 12.0, "end": 30.0, "keep": False, "title": "A", "note": "", "speed": 2, "thumb": None},
        {"start": 35.0, "end": 60.0, "keep": True, "title": "B", "note": "", "speed": None, "thumb": "chapter_02.jpg"}]}
    status, _, raw = request(port, "PUT", "/api/chapters", body)
    assert status == 200
    ch = app.load()["chapters"]
    assert [c["id"] for c in ch] == [1, 2, 3]
    assert ch[1]["thumb"].startswith("cut_") and made == [21.0, 47.5]  # chapter_02.jpg is missing in the fixture
    assert ch[2]["length"] == "0:25" and ch[2]["idle_pct"] == 20
    assert ch[0]["thumb"] == "chapter_01.jpg"


@pytest.mark.parametrize("chapters", [
    [{"start": 0, "end": 40}, {"start": 30, "end": 60}],     # overlap
    [{"start": 10, "end": 5}],                                # backwards
    [{"start": 0, "end": 70}],                                # past the end
    [],                                                       # empty
    [{"start": 0, "end": 10, "thumb": "../x.jpg"}],           # bad thumb
])
def test_replace_rejects_bad_structure(server, chapters):
    port, app = server
    status, _, _ = request(port, "PUT", "/api/chapters", {"replace": True, "chapters": chapters})
    assert status == 400
    assert len(app.load()["chapters"]) == 2


def test_open_video_switches_to_analyzed_video(server, tmp_path):
    port, app = server
    other = tmp_path / "other.mov"
    other.write_bytes(b"x")
    out = tmp_path / "other_vidcut"
    out.mkdir()
    (out / "chapters.json").write_text(json.dumps({"video": str(other), "duration": 1, "chapters": []}))
    status, _, body = request(port, "POST", "/api/open", {"path": str(other)})
    assert status == 200 and json.loads(body)["state"] == "ready"
    assert app.video == other.resolve() and app.out == out


def test_open_video_rejects_bad_paths(server, tmp_path):
    port, app = server
    before = app.video
    (tmp_path / "notes.txt").write_text("x")
    for bad in ["rec.mp4", str(tmp_path / "missing.mp4"), str(tmp_path / "notes.txt"), 5]:
        status, _, _ = request(port, "POST", "/api/open", {"path": bad})
        assert status == 400, bad
    assert app.video == before


def test_open_video_cancelled_and_busy(server):
    _, app = server
    assert app.open_video({}, picker=lambda: None)["state"] == "cancelled"
    app.job = {"state": "running"}
    with pytest.raises(Busy):
        app.open_video({})


def test_open_video_foreign_origin_forbidden(server):
    port, _ = server
    status, _, _ = request(port, "POST", "/api/open", {}, {"Origin": "http://evil.example"})
    assert status == 403


def test_cuts_are_saved_merged_and_validated(server):
    port, app = server
    status, _, body = request(port, "PUT", "/api/chapters", {"cuts": [[10, 12], [11, 15], [1, 2]]})
    assert status == 200 and json.loads(body)["cuts"] == [[1.0, 2.0], [10.0, 15.0]]
    for bad in [[[5, 4]], [[0, 999]], [["a", 2]], "x", [[1]]]:
        status, _, _ = request(port, "PUT", "/api/chapters", {"cuts": bad})
        assert status == 400, bad
    assert app.load()["cuts"] == [[1.0, 2.0], [10.0, 15.0]]
