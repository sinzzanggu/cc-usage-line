import json
import re

from cc_usage_line import state as S
from cc_usage_line.render import Window, render

NOW = 1_900_000_000.0
H = 3600
ANSI = re.compile(r"\033\[[0-9;]*m")


def visible(s):
    return ANSI.sub("", s).replace(" ", " ").replace("​", "")


def payload(five, five_reset, **extra):
    d = {"rate_limits": {"five_hour": {"used_percentage": five, "resets_at": five_reset}}}
    d.update(extra)
    return json.dumps(d)


# ── 샘플 / 최근 속도 ─────────────────────────────────────────────────
def test_samples_dedupe_and_trim():
    st = {}
    assert S.record_samples(st, {"5h": 10}, NOW)
    assert not S.record_samples(st, {"5h": 10}, NOW + 5)        # 같은 값, 30초 안 → 생략
    assert S.record_samples(st, {"5h": 10}, NOW + 40)           # 30초 지나면 기록
    assert S.record_samples(st, {"5h": 11}, NOW + 41)           # 값이 바뀌면 바로 기록
    assert len(st["samples"]["5h"]) == 3
    S.record_samples(st, {"5h": 12}, NOW + S.KEEP + 100)
    assert all(NOW + S.KEEP + 100 - t <= S.KEEP for t, _ in st["samples"]["5h"])


def test_reset_clears_old_samples():
    st = {}
    S.record_samples(st, {"5h": 80}, NOW)
    S.record_samples(st, {"5h": 2}, NOW + 60)  # 리셋 지남
    assert [u for _, u in st["samples"]["5h"]] == [2]


def test_recent_rate_needs_enough_span():
    st = {}
    S.record_samples(st, {"5h": 10}, NOW)
    S.record_samples(st, {"5h": 12}, NOW + 5 * 60)
    assert S.recent_rate(st, "5h", NOW + 5 * 60) is None          # 5분뿐 → 없음
    S.record_samples(st, {"5h": 20}, NOW + 20 * 60)
    r = S.recent_rate(st, "5h", NOW + 20 * 60)
    assert abs(r - 10 / (20 * 60)) < 1e-9                         # 20분에 10% = 0.5%/분


def test_recent_rate_overrides_average():
    """오전에 쉬다가 지금 몰아 쓰는 중: 평균은 느긋하지만 최근 속도는 위험."""
    w = Window("5h", 30, NOW + 2 * H, 5 * H)                       # 3시간 지나 30% → 평균 10%/h
    assert w.projected(NOW) == 50
    assert w.time_to_empty(NOW) is None                            # 평균으론 리셋 전에 안 바닥남
    w.recent_rate = 40 / H                                         # 최근엔 시간당 40%
    assert w.projected(NOW) == 110
    assert round(w.time_to_empty(NOW) / 60) == 105                 # 70%/40%h = 1h45m < 2h


def test_render_records_samples_to_state(tmp_path):
    p = tmp_path / "state.json"
    render(payload(30, NOW + 2 * H), buddy=True, now=NOW, width=80, state_path=p)
    assert json.loads(p.read_text())["samples"]["5h"][0][1] == 30


def test_corrupt_state_is_ignored(tmp_path):
    p = tmp_path / "state.json"
    p.write_text("{not json")
    out = render(payload(30, NOW + 2 * H), buddy=True, now=NOW, width=80, state_path=p)
    assert "5h" in visible(out)


# ── hook 플래그 ──────────────────────────────────────────────────────
def test_flags_per_session_and_stale():
    st = {}
    S.set_flag(st, "A", "waiting", NOW)
    assert S.get_flag(st, "A", NOW + 10) == "waiting"
    assert S.get_flag(st, "B", NOW + 10) is None                  # 다른 세션엔 안 보임
    assert S.get_flag(st, "A", NOW + S.STALE_FLAG + 1) is None    # 오래되면 무시
    S.clear_flags(st, "A")
    assert S.get_flag(st, "A", NOW + 10) is None


def test_waiting_flag_takes_over_buddy(tmp_path):
    p = tmp_path / "state.json"
    st = {}
    S.set_flag(st, "sess1", "waiting", NOW)
    S.save(st, p)
    out = render(payload(30, NOW + 2 * H, session_id="sess1"), buddy=True, now=NOW, width=80,
                 lang="ko", state_path=p)
    top = visible(out).split("\n")[0]
    assert "허락" in top or "물어보고" in top


# ── 잔소리 ──────────────────────────────────────────────────────────
def lines_over_time(raw, **kw):
    return {visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko", use_state=False, **kw)).split("\n")[0]
            for dt in range(0, 60)}


def test_context_nag_and_gauge():
    raw = payload(30, NOW + 2 * H, context_window={"used_percentage": 88})
    out = visible(render(raw, buddy=True, now=NOW, width=80, use_state=False))
    assert "ctx" in out.split("\n")[3] and "88%" in out
    assert any("/compact" in l for l in lines_over_time(raw))


def test_context_full_is_louder():
    raw = payload(30, NOW + 2 * H, context_window={"used_percentage": 97})
    assert any("꽉" in l or "97%" in l for l in lines_over_time(raw))


def test_no_context_nag_when_low():
    raw = payload(30, NOW + 2 * H, context_window={"used_percentage": 40})
    assert not any("/compact" in l for l in lines_over_time(raw))


def test_rest_nag_after_two_hours():
    raw = payload(30, NOW + 2 * H, cost={"total_duration_ms": 2.5 * H * 1000})
    assert any("두 시간" in l or "기지개" in l for l in lines_over_time(raw))
    raw = payload(30, NOW + 2 * H, cost={"total_duration_ms": 4.5 * H * 1000})
    assert any("네 시간" in l or "밥" in l for l in lines_over_time(raw))


def test_nags_interleave_with_mood_lines():
    raw = payload(30, NOW + 2 * H, context_window={"used_percentage": 88})
    seen = lines_over_time(raw)
    assert any("/compact" in l or "찼어" in l for l in seen)
    assert any("넉넉" in l or "천천히" in l or "열심" in l or "차 한잔" in l for l in seen)


# ── 실제 작업 시간 ─────────────────────────────────────────────────
def test_work_duration_counts_since_last_break():
    st = {}
    S.touch_activity(st, "s", NOW)
    S.touch_activity(st, "s", NOW + 10 * 60)
    assert S.work_duration(st, "s", NOW + 15 * 60) == 15 * 60
    # 40분 쉬고 돌아옴 → 다시 0부터
    S.touch_activity(st, "s", NOW + 55 * 60)
    assert S.work_duration(st, "s", NOW + 60 * 60) == 5 * 60
    # 마지막 프롬프트 뒤로 30분 넘게 조용하면 지금 쉬는 중 → 0
    assert S.work_duration(st, "s", NOW + 55 * 60 + 31 * 60) == 0.0
    assert S.work_duration(st, "other", NOW) is None
    assert S.work_duration(st, None, NOW) is None


def test_flags_do_not_erase_work_time():
    st = {}
    S.touch_activity(st, "s", NOW)
    S.set_flag(st, "s", "waiting", NOW + 60)
    S.clear_flags(st, "s")
    assert S.work_duration(st, "s", NOW + 120) == 120


def test_rest_nag_prefers_hook_work_time_over_session_time(tmp_path):
    """세션은 5시간 열려 있었지만 hook 기록상 방금 돌아왔으면 잔소리하지 않는다."""
    p = tmp_path / "state.json"
    st = {}
    S.touch_activity(st, "s1", NOW - 5 * 60)
    S.save(st, p)
    raw = payload(30, NOW + 2 * H, session_id="s1", cost={"total_duration_ms": 5 * H * 1000})
    seen = {visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko", state_path=p)).split("\n")[0]
            for dt in range(0, 60)}
    assert not any("시간째" in l or "밥" in l or "기지개" in l for l in seen), seen


def test_rest_nag_falls_back_to_session_time_without_hooks():
    raw = payload(30, NOW + 2 * H, session_id="s1", cost={"total_duration_ms": 2.5 * H * 1000})
    assert any("두 시간" in l or "기지개" in l for l in lines_over_time(raw))
