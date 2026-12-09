import json
import re

import pytest

from cc_usage_line import characters
from cc_usage_line.buddy import GREEN, RED, Canvas, Gauge, layout, mood_for, pick_line, render_buddy, text_width, timeline
from cc_usage_line.render import render

CH = characters.load("grandpa")

NOW = 1_900_000_000.0
H = 3600
ANSI = re.compile(r"\033\[[0-9;]*m")


def visible(line):
    return ANSI.sub("", line).replace("\u00a0", " ").replace("\u200b", "")


def payload(five=None, seven=None, five_reset=None, seven_reset=None):
    rl = {}
    if five is not None:
        rl["five_hour"] = {"used_percentage": five, "resets_at": five_reset}
    if seven is not None:
        rl["seven_day"] = {"used_percentage": seven, "resets_at": seven_reset}
    return json.dumps({"rate_limits": rl})


def test_grandpa_pack_loads_and_is_well_formed():
    assert CH.width == 10 and CH.height == 8 and CH.rows == 4
    for name in ("stand", "step", "poke_hi", "poke_lo", "sweat", "angry", "doze", "nod"):
        assert name in CH.sprites
    assert "ko" in CH.lines and "en" in CH.lines
    assert characters.available() == ["grandpa"]


def test_broken_pack_is_rejected(tmp_path, monkeypatch):
    import json
    d = tmp_path / "bad"
    d.mkdir()
    (d / "character.json").write_text(json.dumps({"size": [4, 2], "palette": {"X": [1, 2, 3]},
        "scenes": {m: [["stand", "home"]] for m in characters.MOODS}}))
    for n in ("stand", "step", "poke_hi"):
        (d / f"{n}.txt").write_text("XXXX\nXXXX\n")
    monkeypatch.setattr(characters.resources, "files", lambda _: tmp_path)
    with pytest.raises(characters.CharacterError, match="poke_lo"):
        characters.load("bad")
    (d / "poke_lo.txt").write_text("XXQX\nXXXX\n")  # 팔레트에 없는 글자
    with pytest.raises(characters.CharacterError, match="팔레트"):
        characters.load("bad")
    with pytest.raises(characters.CharacterError, match="찾을 수"):
        characters.load("nope")


def test_moods():
    assert mood_for(50, 20) == "calm"
    assert mood_for(90, 40) == "worry"
    assert mood_for(130, 60) == "panic"
    assert mood_for(105, 60) == "worry"  # 100~110%는 오차 범위 → 주의
    assert mood_for(None, 99.5) == "empty"
    assert mood_for(None, 85) == "worry"  # 예측이 없으면 현재 사용률로


def test_poke_lands_next_to_gauge():
    """지팡이 끝이 게이지 바로 왼쪽 칸에 닿아야 한다."""
    x_max, gx = layout(80, CH.width)
    for name, row in (("poke_hi", 1), ("poke_lo", 2)):
        cv = Canvas(80, 4)
        cv.sprite(x_max, CH.sprite(name), CH.palette)
        assert cv.cells[row][gx - 1].ch in "▀▄", row


def test_wide_chars_take_two_cells():
    cv = Canvas(20, 1)
    end = cv.text(0, 0, "허허 ok")
    assert end == text_width("허허 ok") == 7
    assert cv.cells[0][1].cont


def test_canvas_never_overflows_width():
    for width in (50, 64, 80, 120):
        for mood in ("calm", "worry", "panic", "empty", "sleep"):
            x_max, _ = layout(width, CH.width)
            for t in range(len(timeline(CH, mood, x_max, True))):
                g = (Gauge("5h", 100, RED, "0h42m"), Gauge("7d", 100, RED, "Wed 09:00"))
                cv = render_buddy(CH, g, mood, True, t, width, "ko", {"reset": "Wed 09:00", "gap": "1일 23시간", "proj": "99"})
                for line in cv.to_ansi():
                    assert text_width(visible(line)) <= width


def test_walk_cycle_moves_then_pokes():
    x_max, _ = layout(80, CH.width)
    frames = timeline(CH, "calm", x_max, True)
    xs = [x for _, x, _ in frames]
    assert xs[0] == 0 and max(xs) == x_max and xs[-1] == 0
    assert any(poked for _, _, poked in frames)


def test_render_buddy_four_lines_and_targets_worse_window():
    raw = payload(five=10, seven=90, five_reset=NOW + 4 * H, seven_reset=NOW + 3600)
    out = render(raw, buddy=True, now=NOW, width=80, lang="ko")
    lines = out.split("\n")
    assert len(lines) == 4
    assert "7d" in visible(lines[2])


def test_render_buddy_sleeps_without_data():
    out = render("{}", buddy=True, now=NOW, width=80, lang="en")
    assert "zzZ" in visible(out)


def test_buddy_falls_back_when_narrow_or_no_color():
    raw = payload(five=30, seven=20)
    assert render(raw, buddy=True, width=40, use_color=False, now=NOW) == "5h 30% │ 7d 20%"
    assert "\n" not in render(raw, buddy=True, width=40, now=NOW)
    assert "\n" not in render(raw, buddy=True, width=120, use_color=False, now=NOW)


def test_buddy_handles_garbage():
    for raw in ["", "not json", '{"rate_limits": {"five_hour": {"used_percentage": "x"}}}']:
        assert isinstance(render(raw, buddy=True, now=NOW, width=80), str)


def test_buddy_bar_color_follows_pace_not_absolute():
    # 5시간 창의 1시간만 지났는데 30% 사용 → 예상 150% → 위험(빨강), 숫자는 30% 그대로
    raw = payload(five=30, five_reset=NOW + 4 * H)
    out = render(raw, buddy=True, now=NOW, width=80, lang="ko")
    gauge_line = out.split("\n")[1]
    assert re.search(r"38;2;243;139;168m5h\xa0█", gauge_line)  # 빨간 막대
    assert "166;227;161" not in gauge_line                       # 초록 아님
    assert "30%" in visible(gauge_line)


def test_panic_line_compares_with_reset():
    # 1시간에 30% → 남은 70%는 2시간 20분 뒤 바닥, 리셋은 4시간 뒤 → 리셋보다 1시간 40분 먼저
    raw = payload(five=30, five_reset=NOW + 4 * H)
    seen = {visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko")).split("\n")[0] for dt in range(0, 40)}
    assert any(re.search(r"리셋보다 1시간 [34]\d분 먼저", l) for l in seen), seen


def test_barely_over_is_tight_not_panic():
    # 사용자 사례: 리셋 2분 전에 바닥 → 지팡이 휘두르지 않고 '아슬아슬'
    # 5시간 창, 1시간 57분 경과에 39.5% 사용 → 3시간 1분 뒤 바닥, 리셋은 3시간 3분 뒤
    raw = payload(five=39.5, five_reset=NOW + 3 * H + 3 * 60)
    seen = {visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko")).split("\n")[0] for dt in range(0, 40)}
    assert not any("먼저 바닥나!" in l or "다 쓰겠다" in l for l in seen), seen
    assert any("아슬아슬" in l for l in seen), seen


def test_proj_line_never_says_over_100():
    raw = payload(five=39.5, five_reset=NOW + 3 * H + 3 * 60)
    for dt in range(0, 40):
        assert "리셋 땐 10" not in render(raw, buddy=True, now=NOW + dt, width=80, lang="ko")


def test_no_eta_when_reset_comes_first():
    from cc_usage_line.render import Window
    w = Window("5h", 50, NOW + 1 * H, 5 * H)   # 4시간에 50% → 남은 50%엔 4시간 필요, 리셋은 1시간 뒤
    assert w.time_to_empty(NOW) is None
    w = Window("5h", 60, NOW + 2.5 * H, 5 * H)  # 2.5시간에 60% → 남은 40%는 1시간 40분
    assert round(w.time_to_empty(NOW) / 60) == 100


def test_fmt_duration():
    from cc_usage_line.render import fmt_duration
    assert fmt_duration(100 * 60, "ko") == "1시간 40분"
    assert fmt_duration(3 * 3600, "ko") == "3시간"
    assert fmt_duration(30 * 3600, "ko") == "1일 6시간"
    assert fmt_duration(20, "ko") == "금방"
    assert fmt_duration(100 * 60, "en") == "1h40m"


def test_lines_without_values_are_skipped():
    for t in range(100):
        line = pick_line(CH, "ko", "panic", {}, t, 2)
        assert "{" not in line and line
    assert "1시간" in pick_line(CH, "ko", "panic", {"gap": "1시간"}, 0, 2)


def test_line_holds_for_a_while_in_short_cycles():
    from cc_usage_line.buddy import LINE_HOLD
    first = [pick_line(CH, "ko", "panic", {"gap": "1시간"}, t, 2) for t in range(LINE_HOLD)]
    assert len(set(first)) == 1


def test_empty_line_says_when_it_resets():
    raw = payload(five=100, five_reset=NOW + 42 * 60 + 30)
    seen = {visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko")).split("\n")[0] for dt in range(0, 20)}
    assert any("42분 뒤" in l for l in seen), seen


def test_leading_space_survives_js_trim():
    """JS String.prototype.trim()이 지우는 공백(U+00A0 포함)으로 줄이 시작하면 안 된다."""
    js_whitespace = " \t\n\v\f\r\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
    x_max, _ = layout(80, CH.width)
    for t in range(30):
        g = (Gauge("5h", 30, GREEN, "2h"), Gauge("7d", 20, GREEN, "Fri"))
        lines = render_buddy(CH, g, "calm", True, t, 80, "ko").to_ansi()
        for line in lines:
            assert line[0] not in js_whitespace
        # 걷는 동안 할아버지 위치(첫 그림 칸)가 실제로 바뀌어야 한다
    xs = set()
    for t in range(30):
        top = visible(render_buddy(CH, g, "calm", True, t, 80, "ko").to_ansi()[1])
        xs.add(len(top) - len(top.lstrip(" ")))
    assert len(xs) > 3, xs


def test_unknown_character_falls_back_to_one_line():
    raw = payload(30, 20)
    out = render(raw, buddy=True, now=NOW, width=80, use_state=False, character="nope")
    assert "\n" not in out and "5h" in visible(out)


def test_aquarium_shows_album_and_hint():
    from cc_usage_line.buddy import AQUARIUM_MIN
    g = (Gauge("5h", 30, GREEN, "2h"), Gauge("7d", 20, GREEN, "Fri"))
    album = {"crucian": {"n": 2}, "carp": {"n": 1}, "boot": {"n": 1}, "ring": {"n": 1}}
    aq = {"album": album, "new": None, "new_name": "", "total_kinds": 17}
    out = [visible(l) for l in render_buddy(CH, g, "calm", True, 0, 120, "ko", {}, None, (), 40, aq).to_ansi()]
    assert "!cc-usage-line album" in out[3] and "4/17" in out[3]
    assert "∟" in out[3] and "○" in out[3]                    # 장화·반지는 바닥
    swim = out[1] + out[2]
    assert "<><" in swim or "><>" in swim
    assert "<°)><" in swim or "><(°>" in swim
    for t in range(0, 200, 7):                                # 폭을 절대 넘지 않는다
        for l in render_buddy(CH, g, "calm", True, t, 100, "ko", {}, None, (), 40, aq).to_ansi():
            assert text_width(visible(l)) <= 100
    # 좁으면 생략
    out = [visible(l) for l in render_buddy(CH, g, "calm", True, 0, 70, "ko", {}, None, (), 40, aq).to_ansi()]
    assert "album" not in "".join(out)


def test_aquarium_new_notice():
    g = (Gauge("5h", 30, GREEN, "2h"), Gauge("7d", 20, GREEN, "Fri"))
    aq = {"album": {"carp": {"n": 1}}, "new": "carp", "new_name": "잉어", "total_kinds": 17}
    out = "\n".join(visible(l) for l in render_buddy(CH, g, "calm", True, 0, 120, "ko", {}, None, (), 40, aq).to_ansi())
    assert "새 식구" in out and "잉어" in out and "1/17" in out
