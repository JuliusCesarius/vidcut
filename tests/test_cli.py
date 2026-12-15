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
