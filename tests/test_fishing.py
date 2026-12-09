import json
import random
import re
from collections import Counter

from cc_usage_line import fishing as F
from cc_usage_line.render import render

NOW = 1_900_000_000.0
H = 3600
ANSI = re.compile(r"\033\[[0-9;]*m")


def visible(s):
    return ANSI.sub("", s).replace(" ", " ").replace("​", "")


def payload(**extra):
    d = {"session_id": "s1", "rate_limits": {"five_hour": {"used_percentage": 30, "resets_at": NOW + 2 * H}}}
    d.update(extra)
    return json.dumps(d)


def test_roll_is_tiered_by_duration():
    rng = random.Random(1)
    short = Counter(F.roll(3, rng) for _ in range(2000))
    long_ = Counter(F.roll(900, rng) for _ in range(2000))
    assert short["boot"] + short["can"] > 0 and long_["boot"] + long_["can"] == 0
    assert long_["big_carp"] > 0 and short["big_carp"] == 0
    assert short[None] > long_[None]  # 짧게 기다리면 허탕이 더 잦다
    assert all(k is None or k in F.ITEMS for k in list(short) + list(long_))


def test_start_finish_records_album():
    st, rng = {}, random.Random(7)
    F.start(st, "s1", NOW)
    assert F.status(st, "s1", NOW + 10)["mode"] == "fishing"
    res = F.finish(st, "s1", NOW + 120, rng)
    assert res["sec"] == 120
    assert F.status(st, "s1", NOW + 125)["mode"] == "catch"
    assert F.status(st, "s1", NOW + 120 + F.CATCH_SHOW + 1) is None
    if res["item"]:
        assert st["album"][res["item"]]["n"] == 1
    assert F.finish(st, "s1", NOW + 200) is None  # 낚시 중이 아니면 없음


def test_too_short_response_is_not_fishing():
    st = {}
    F.start(st, "s1", NOW)
    assert F.status(st, "s1", NOW + 1) is None       # 찌 던질 틈도 없음
    assert F.finish(st, "s1", NOW + 1) is None
    assert "last_catch" not in st["sessions"]["s1"]


def test_new_prompt_restarts_fishing_and_hides_old_catch():
    st = {}
    F.start(st, "s1", NOW)
    F.finish(st, "s1", NOW + 60, random.Random(3))
    F.start(st, "s1", NOW + 70)
    assert "last_catch" not in st["sessions"]["s1"]


def test_line_kinds():
    assert F.line_kind(None) == "miss"
    assert F.line_kind("boot") == "junk"
    assert F.line_kind("carp") == "catch"
    assert F.line_kind("big_carp") == "big"
    assert F.line_kind("ring") == "rare"
    assert F.line_kind("dragon") == "rare"


def test_render_fishing_scene(tmp_path):
    p = tmp_path / "state.json"
    st = {"sessions": {"s1": {"fishing_since": NOW - 30}}}
    p.write_text(json.dumps(st))
    out = visible(render(payload(), buddy=True, now=NOW, width=80, lang="ko", state_path=p))
    lines = out.split("\n")
    assert "╮" in lines[2] and "~" in lines[3]  # 낚싯줄과 물결
    assert any(w in lines[0] for w in ("찌", "입질", "기다림", "잔잔"))


def test_render_catch_scene(tmp_path):
    p = tmp_path / "state.json"
    st = {"sessions": {"s1": {"last_catch": {"item": "carp", "sec": 90, "at": NOW - 5}}}}
    p.write_text(json.dumps(st))
    out = visible(render(payload(), buddy=True, now=NOW, width=80, lang="ko", state_path=p))
    assert "잉어" in out and "<°)))><" in out


def test_fishing_continues_in_panic_with_warning_lines(tmp_path):
    """한도가 위험해도 낚시는 한다. 대신 경고 멘트가 낚시 멘트 사이에 끼어든다."""
    p = tmp_path / "state.json"
    p.write_text(json.dumps({"sessions": {"s1": {"fishing_since": NOW - 30}}}))
    raw = json.dumps({"session_id": "s1", "rate_limits": {"five_hour": {"used_percentage": 60, "resets_at": NOW + 2.5 * H}}})
    tops, ponds = set(), 0
    for dt in range(0, 40):
        out = visible(render(raw, buddy=True, now=NOW + dt, width=80, lang="ko", state_path=p))
        lines = out.split("\n")
        ponds += "~" in lines[3]
        tops.add(lines[0])
    assert ponds == 40                                           # 연못이 계속 보인다
    assert any("먼저" in l or "바닥" in l for l in tops), tops    # 경고 멘트
    assert any(w in l for l in tops for w in ("찌", "입질", "기다림", "잔잔"))  # 낚시 멘트


def test_empty_stops_fishing(tmp_path):
    p = tmp_path / "state.json"
    p.write_text(json.dumps({"sessions": {"s1": {"fishing_since": NOW - 30}}}))
    raw = json.dumps({"session_id": "s1", "rate_limits": {"five_hour": {"used_percentage": 100, "resets_at": NOW + 2 * H}}})
    out = visible(render(raw, buddy=True, now=NOW, width=80, lang="ko", state_path=p))
    assert "~" not in out.split("\n")[3]


def test_album_lines():
    st = {"album": {"carp": {"n": 3, "first": NOW, "best_sec": 252}, "boot": {"n": 1, "first": NOW, "best_sec": 4}}}
    lines = F.album_lines(st, "ko")
    assert "2종 / 4마리" in lines[0]
    assert any("잉어" in l and "×3" in l and "4분 12초" in l for l in lines)
    assert lines[-1].endswith(f"{len(F.ITEMS) - 2}종")
    assert "Album" in F.album_lines({}, "en")[0]


def test_new_species_notice_then_aquarium(tmp_path):
    p = tmp_path / "state.json"
    p.write_text(json.dumps({"album": {"carp": {"n": 1, "first": NOW - 5, "best_sec": 90}}}))
    fresh = visible(render(payload(), buddy=True, now=NOW, width=120, lang="ko", state_path=p))
    later = visible(render(payload(), buddy=True, now=NOW + 60, width=120, lang="ko", state_path=p))
    assert "새 식구" in fresh and "새 식구" not in later
    assert "1/17" in later and "album" in later
