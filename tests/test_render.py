import json

from cc_usage_line.render import WAITING, render


def payload(five=None, seven=None):
    rl = {}
    if five is not None:
        rl["five_hour"] = {"used_percentage": five, "resets_at": 1900000000}
    if seven is not None:
        rl["seven_day"] = {"used_percentage": seven, "resets_at": 1900000000}
    return json.dumps({"model": {"display_name": "Opus"}, "rate_limits": rl})


def test_both_windows():
    assert render(payload(34, 15.6), use_color=False) == "5h 34% │ 7d 16%"


def test_one_window_missing():
    assert render(payload(five=50), use_color=False) == "5h 50% │ 7d --"


def test_no_rate_limits_yet():
    raw = json.dumps({"model": {"display_name": "Opus"}})
    assert render(raw, use_color=False) == WAITING


def test_garbage_and_empty_input_never_raise():
    for raw in ["", "   ", "not json", "[]", "null", '{"rate_limits": 5}',
                '{"rate_limits": {"five_hour": {"used_percentage": "abc"}}}']:
        assert render(raw, use_color=False) == WAITING


def test_colors():
    out = render(payload(10, 90))
    assert "\033[32m10%" in out  # 초록
    assert "\033[31m90%" in out  # 빨강
