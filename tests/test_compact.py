import json
import re

from cc_usage_line import state as S
from cc_usage_line.render import render

NOW = 1_900_000_000.0
H = 3600
ANSI = re.compile(r"\033\[[0-9;]*m")


def visible(s):
    return ANSI.sub("", s).replace(" ", " ").replace("​", "")


def raw(ctx):
    return json.dumps({"session_id": "s1", "context_window": {"used_percentage": ctx},
                       "rate_limits": {"five_hour": {"used_percentage": 30, "resets_at": NOW + 2 * H}}})


def tops(p, ctx, start, n=30):
    return {visible(render(raw(ctx), buddy=True, now=start + dt, width=80, lang="ko", state_path=p)).split("\n")[0]
            for dt in range(n)}


def test_remember_ctx_only_writes_on_change():
    st = {}
    assert S.remember_ctx(st, "s1", 88.4)
    assert not S.remember_ctx(st, "s1", 88.0)
    assert S.remember_ctx(st, "s1", 89)
    assert not S.remember_ctx(st, None, 50)


def test_compaction_flow_shows_before_and_after(tmp_path):
    p = tmp_path / "state.json"
    render(raw(88), buddy=True, now=NOW, width=80, state_path=p)     # 상태줄이 88%를 봄
    st = S.load(p)
    S.compact_start(st, "s1", NOW + 1)
    S.save(st, p)
    during = tops(p, 88, NOW + 2, 10)
    assert any("꾹꾹" in l or "정리" in l or "요약" in l for l in during), during

    st = S.load(p)
    S.compact_end(st, "s1", NOW + 15)
    S.save(st, p)
    after = tops(p, 12, NOW + 16, 18)
    assert all("88%가 12%로" in l for l in after), after   # 숫자를 알면 그 멘트만
    assert not any("꾹꾹" in l for l in tops(p, 12, NOW + 15 + S.COMPACTED_SHOW + 1, 3))


def test_missed_end_signal_resolves_by_ctx_drop_or_timeout(tmp_path):
    p = tmp_path / "state.json"
    st = {"sessions": {"s1": {"compacting": int(NOW), "compact_from": 90}}}
    S.save(st, p)
    assert S.compact_status(st, "s1", NOW + 10, 85)["mode"] == "compacting"
    assert S.compact_status(st, "s1", NOW + 10, 15)["mode"] == "compacted"    # 확 줄었으면 끝난 것
    assert S.compact_status(st, "s1", NOW + S.COMPACT_STALE + 1, 85) is None   # 오래되면 끝


def test_compacted_without_known_before_skips_number_line(tmp_path):
    p = tmp_path / "state.json"
    S.save({"sessions": {"s1": {"compacted": {"at": int(NOW), "from": None}}}}, p)
    seen = tops(p, 12, NOW, 18)
    assert not any("%가" in l for l in seen)
    assert any("접어" in l or "정리 끝" in l for l in seen), seen


def test_compacting_beats_fishing(tmp_path):
    p = tmp_path / "state.json"
    S.save({"sessions": {"s1": {"compacting": int(NOW), "fishing_since": int(NOW) - 30}}}, p)
    out = visible(render(raw(88), buddy=True, now=NOW + 1, width=80, lang="ko", state_path=p))
    assert "~" not in out.split("\n")[3]


def test_hook_actions(tmp_path, monkeypatch):
    from cc_usage_line.cli import hook
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    st = {"sessions": {"s1": {"last_ctx": 91}}}
    S.save(st)
    assert hook("compact_start", '{"session_id": "s1", "trigger": "auto"}') == 0
    s = S.load()["sessions"]["s1"]
    assert "compacting" in s and s["compact_from"] == 91
    assert hook("compact_end", '{"session_id": "s1"}') == 0
    s = S.load()["sessions"]["s1"]
    assert "compacting" not in s and s["compacted"]["from"] == 91
