from vidcut.redact import join, plan_boxes, sensitive_ranges
from vidcut.cli import fmt, parse_time, subtract, plan_cut


def test_parse_time():
    assert parse_time("5:00") == 300
    assert parse_time("90") == 90
    assert parse_time("4.5m") == 270
    assert parse_time("1:02:30") == 3750


def test_fmt():
    assert fmt(300) == "5:00"
    assert fmt(65.4) == "1:05"


def test_subtract_cuts_idle_with_padding():
    assert subtract([(0, 100)], [(40, 60)], pad=0.5) == [(0, 40.5), (59.5, 100)]


def test_subtract_ignores_idle_outside():
    assert subtract([(0, 30)], [(40, 60)], pad=0.5) == [(0, 30)]


def test_plan_cut_fixed_and_auto_speeds():
    from vidcut.cli import plan_cut
    chapters = [
        {"keep": True, "start": 0, "end": 100},                    # auto
        {"keep": True, "start": 100, "end": 160, "speed": 0.5},    # slowed: 120 s out
        {"keep": False, "start": 160, "end": 400},
    ]
    segs, auto, needed, final = plan_cut(chapters, [], 0.5, True, 170, 4)
    assert [round(sp, 2) for _, _, sp in segs] == [2.0, 0.5]
    assert auto == needed == 2.0
    assert round(final, 2) == 170.0


def test_plan_cut_caps_when_fixed_parts_fill_target():
    from vidcut.cli import plan_cut
    chapters = [{"keep": True, "start": 0, "end": 60},
                {"keep": True, "start": 60, "end": 120, "speed": 1}]
    segs, auto, needed, final = plan_cut(chapters, [], 0.5, True, 50, 4)
    assert needed == float("inf") and auto == 4
    assert round(final, 2) == 75.0


def test_plan_cut_removes_hand_cuts():
    chapters = [{"start": 0.0, "end": 30.0, "keep": True}]
    segs, _, _, final = plan_cut(chapters, [], 0.5, False, 300, 4.0, [[10.0, 20.0]])
    assert [(s, e) for s, e, _ in segs] == [(0.0, 10.0), (20.0, 30.0)]
    assert final == 20.0


def test_fill_stretches_blocks_to_target():
    chapters = [{"start": 0.0, "end": 40.0, "keep": True}]
    idle = [(1.0, 19.0), (21.0, 40.0)]
    cuts = [[10.0, 12.0]]
    _, _, _, short = plan_cut(chapters, idle, 0.5, False, 10, 4.0, cuts)
    segs, auto, _, final = plan_cut(chapters, idle, 0.5, False, 10, 4.0, cuts, True)
    assert short < 6
    assert abs(final - 10) < 0.05 and abs(auto - 1.0) < 1e-6
    assert all(e <= 10.0 or s >= 12.0 for s, e, _ in segs)
    assert all(a[1] <= b[0] + 1e-6 for a, b in zip(segs, segs[1:]))
    _, _, _, capped = plan_cut(chapters, idle, 0.5, False, 500, 4.0, cuts, True)
    assert abs(capped - 38.0) < 0.05


def words(line):
    return [{"t": t, "b": [i * 100, 10, 80, 20]} for i, t in enumerate(line.split())]


def test_sensitive_ranges_patterns_and_terms():
    hit = lambda line, terms=(): [words(line)[i]["t"] for i in sensitive_ranges(words(line), list(terms))]
    assert hit("call +52 55 1234 5678 now") == ["+52", "55", "1234", "5678"]
    assert hit("mail ana.p@acme.mx today") == ["ana.p@acme.mx"]
    assert hit("Junta con José Pérez hoy", ["jose perez"]) == ["José", "Pérez"]
    assert hit("Vacme-portal #764", ["acme"]) == ["Vacme-portal"]
    assert hit("aws_connect up", ["connect"]) == ["aws_connect"]
    assert hit("the banana", ["ana"]) == []
    assert hit("step 3 of 10 at 12:30") == []


def test_plan_boxes_shares_boxes_while_moving():
    ocr = {"frames": 100, "groups": [
        {"from": 0, "lines": [words("Acme invoice")]},
        {"from": 50, "lines": []},
        {"from": 52, "lines": []}]}
    spans = plan_boxes(ocr, ["Acme"])
    boxes = lambda n: [s for s in spans if s["from"] <= n][-1]["boxes"]
    assert [len(boxes(n)) for n in (0, 51, 60)] == [1, 1, 0]


def test_join_never_drops_a_box():
    far = [[784, 1302, 71, 37], [36, 1314, 57, 18], [318, 1314, 70, 18]]
    assert sorted(join(far, 8)) == sorted(far)
    assert join([[50, 10, 40, 20], [10, 12, 36, 20]], 8) == [[10, 10, 80, 22]]


def test_plan_boxes_carries_words_through_ocr_jitter():
    w = lambda t: {"t": t, "b": [10, 10, 100, 20]}
    ocr = {"frames": 200, "groups": [{"from": 0, "lines": [[w("Acrne")]]},
                                    {"from": 60, "lines": [[w("Acme")]]},
                                    {"from": 120, "lines": [[w("Acrne")]]}]}
    assert all(len(s["boxes"]) == 1 for s in plan_boxes(ocr, ["Acme"]))


def test_only_the_sensitive_part_is_covered():
    repo = {"t": "acme-portal", "b": [100, 10, 130, 20]}
    assert sensitive_ranges([repo], ["acme"]) == {0: [(0.0, 4 / 11)]}
    spans = plan_boxes({"frames": 30, "groups": [{"from": 0, "lines": [[repo]]}]}, ["acme"])
    assert spans[0]["boxes"] == [[97, 9, 53, 22]]
