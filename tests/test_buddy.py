import json
import re

from cc_usage_line.buddy import (
    GREEN, RED, SPRITE_H, SPRITE_W, Canvas, Gauge, layout, mood_for, render_buddy, text_width, timeline,
)
from cc_usage_line.render import render

NOW = 1_900_000_000.0
H = 3600
ANSI = re.compile(r"\033\[[0-9;]*m")


def visible(line):
    return ANSI.sub("", line).replace(" ", " ")


def payload(five=None, seven=None, five_reset=None, seven_reset=None):
    rl = {}
    if five is not None:
        rl["five_hour"] = {"used_percentage": five, "resets_at": five_reset}
    if seven is not None:
        rl["seven_day"] = {"used_percentage": seven, "resets_at": seven_reset}
    return json.dumps({"rate_limits": rl})


def test_sprites_are_well_formed():
    from cc_usage_line import buddy
    for name in ("STAND", "STEP", "POKE_HI", "POKE_LO", "SWEAT", "ANGRY", "DOZE", "NOD"):
        s = getattr(buddy, name)
        assert len(s) == SPRITE_H, name
        assert all(len(r) == SPRITE_W for r in s), name
        assert set("".join(s)) <= set(buddy.PALETTE) | {"."}, name


def test_moods():
    assert mood_for(50, 20) == "calm"
    assert mood_for(90, 40) == "worry"
    assert mood_for(130, 60) == "panic"
    assert mood_for(None, 99.5) == "empty"
    assert mood_for(None, 85) == "worry"  # 예측이 없으면 현재 사용률로


def test_poke_lands_next_to_gauge():
    """지팡이 끝이 게이지 바로 왼쪽 칸에 닿아야 한다."""
    from cc_usage_line.buddy import POKE_HI, POKE_LO
    x_max, gx = layout(80)
    for sprite, row in ((POKE_HI, 1), (POKE_LO, 2)):
        cv = Canvas(80, 4)
        cv.sprite(x_max, sprite)
        assert cv.cells[row][gx - 1].ch in "▀▄", row


def test_wide_chars_take_two_cells():
    cv = Canvas(20, 1)
    end = cv.text(0, 0, "허허 ok")
    assert end == text_width("허허 ok") == 7
    assert cv.cells[0][1].cont


def test_canvas_never_overflows_width():
    for width in (50, 64, 80, 120):
        for mood in ("calm", "worry", "panic", "empty", "sleep"):
            x_max, _ = layout(width)
            for t in range(len(timeline(mood, x_max, True))):
                g = (Gauge("5h", 100, RED, "0h42m"), Gauge("7d", 100, RED, "Wed 09:00"))
                cv = render_buddy(g, mood, True, t, width, "ko", {"reset": "Wed 09:00", "eta": "1일 23시간", "proj": "999"})
                for line in cv.to_ansi():
                    assert text_width(visible(line)) <= width


def test_walk_cycle_moves_then_pokes():
    x_max, _ = layout(80)
    frames = timeline("calm", x_max, True)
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


def test_eta_line_when_running_out():
    # 1시간 지나 30% 사용 → 시간당 30% → 남은 70%는 2시간 20분 뒤 바닥 (리셋은 4시간 뒤)
    raw = payload(five=30, five_reset=NOW + 4 * H)
    seen = {visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko")).split("\n")[0] for dt in range(0, 40)}
    assert any("2시간 19분" in l or "2시간 20분" in l for l in seen), seen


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
    from cc_usage_line.buddy import pick_line
    for t in range(100):
        line = pick_line("ko", "panic", {}, t, 2)
        assert "{" not in line and line
    assert "1시간" in pick_line("ko", "panic", {"eta": "1시간"}, 0, 2)


def test_line_holds_for_a_while_in_short_cycles():
    from cc_usage_line.buddy import LINE_HOLD, pick_line
    first = [pick_line("ko", "panic", {"eta": "1시간"}, t, 2) for t in range(LINE_HOLD)]
    assert len(set(first)) == 1


def test_empty_line_says_when_it_resets():
    raw = payload(five=100, five_reset=NOW + 42 * 60 + 30)
    seen = {visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko")).split("\n")[0] for dt in range(0, 20)}
    assert any("42분 뒤" in l for l in seen), seen
