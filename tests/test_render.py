import json
from datetime import datetime

from cc_usage_line.render import WAITING, render

NOW = 1_900_000_000.0
H = 3600


def payload(five=None, seven=None, five_reset=None, seven_reset=None):
    rl = {}
    if five is not None:
        rl["five_hour"] = {"used_percentage": five, "resets_at": five_reset}
    if seven is not None:
        rl["seven_day"] = {"used_percentage": seven, "resets_at": seven_reset}
    return json.dumps({"model": {"display_name": "Opus"}, "rate_limits": rl})


def plain(raw, **kw):
    return render(raw, use_color=False, now=NOW, **kw)


def test_both_windows():
    assert plain(payload(34, 15.6)) == "5h 34% │ 7d 16%"


def test_one_window_missing():
    assert plain(payload(five=50)) == "5h 50% │ 7d --"


def test_no_rate_limits_yet():
    assert plain(json.dumps({"model": {"display_name": "Opus"}})) == WAITING


def test_garbage_and_empty_input_never_raise():
    for raw in ["", "   ", "not json", "[]", "null", '{"rate_limits": 5}',
                '{"rate_limits": {"five_hour": {"used_percentage": "abc"}}}',
                '{"rate_limits": {"five_hour": {"used_percentage": 5, "resets_at": "garbage"}}}']:
        out = plain(raw, resets=True, pace=True)
        assert isinstance(out, str)


def test_colors():
    out = render(payload(10, 90), now=NOW)
    assert "\033[32m10%" in out  # 초록
    assert "\033[31m90%" in out  # 빨강


def test_resets_format():
    seven_reset = NOW + 3 * 24 * H
    raw = payload(30, 22, five_reset=NOW + H + 26 * 60, seven_reset=seven_reset)
    t = datetime.fromtimestamp(seven_reset)
    wd = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[t.weekday()]
    assert plain(raw, resets=True) == f"5h 30% (1h26m) │ 7d 22% ({wd} {t:%H:%M})"


def test_resets_iso_string_and_minutes_only():
    iso = datetime.fromtimestamp(NOW + 9 * 60).astimezone().isoformat()
    assert plain(payload(five=1, five_reset=iso), resets=True).startswith("5h 1% (9m)")


def test_resets_missing_time_is_omitted():
    assert plain(payload(30, 22), resets=True) == "5h 30% │ 7d 22%"


def test_pace():
    # 5시간 창의 절반(2.5h)이 지남
    half = NOW + 2.5 * H
    assert "🟢" in plain(payload(five=30, five_reset=half), pace=True)  # 예상 60%
    assert "🟡" in plain(payload(five=45, five_reset=half), pace=True)  # 예상 90%
    assert "🔴" in plain(payload(five=60, five_reset=half), pace=True)  # 예상 120%


def test_pace_hidden_when_window_just_started():
    just_started = NOW + 5 * H - 60  # 1분 지남
    out = plain(payload(five=10, five_reset=just_started), pace=True)
    assert out == "5h 10% │ 7d --"


def test_pace_and_resets_together():
    out = plain(payload(five=60, five_reset=NOW + 2.5 * H), pace=True, resets=True)
    assert out.startswith("5h 60% 🔴 (2h30m)")
