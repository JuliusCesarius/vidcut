from vidcut.cli import fmt, parse_time, subtract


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
