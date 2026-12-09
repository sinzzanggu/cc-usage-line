"""낚시: Claude가 답하는 동안 기다리는 시간을 낚시 시간으로 바꾼다.

- 프롬프트를 보내면(hook 'prompt') 낚싯대를 드리운다.
- 응답이 끝나면(hook 'stop') 걸린 시간으로 뭐가 잡혔는지 정한다. 오래 기다릴수록 큰 게 나온다.
- 잡은 건 도감(album)에 남는다: 종류별 마릿수, 처음 잡은 날, 가장 오래 기다린 기록.

캐릭터와 무관한 엔진 기능이다. 캐릭터 팩에 'fishing'/'catch' 스프라이트가 있을 때만 그려진다.
"""
from __future__ import annotations

import random
import time
from typing import Optional

CATCH_SHOW = 20          # 잡은 걸 들어 보이는 시간(초)
MIN_FISHING = 3          # 이보다 빨리 끝난 응답은 낚시로 치지 않는다 (찌 던질 틈도 없음)

# id → (ko, en, 희귀도: common/uncommon/rare/legend)
ITEMS = {
    "boot":     ("헌 장화", "an old boot", "junk"),
    "can":      ("빈 깡통", "a tin can", "junk"),
    "weed":     ("물풀", "pond weed", "junk"),
    "minnow":   ("송사리", "a minnow", "common"),
    "loach":    ("미꾸라지", "a loach", "common"),
    "frog":     ("개구리", "a frog", "common"),
    "crucian":  ("붕어", "a crucian carp", "common"),
    "carp":     ("잉어", "a carp", "uncommon"),
    "catfish":  ("메기", "a catfish", "uncommon"),
    "terrapin": ("자라", "a terrapin", "uncommon"),
    "snakehead":("가물치", "a snakehead", "uncommon"),
    "mandarin": ("쏘가리", "a mandarin fish", "rare"),
    "big_carp": ("월척 잉어", "a trophy carp", "rare"),
    "ring":     ("금반지", "a gold ring", "rare"),
    "coin":     ("옛날 엽전", "an old coin", "rare"),
    "turtle":   ("거북이", "a turtle", "rare"),
    "dragon":   ("용", "a dragon", "legend"),
}

# 기다린 시간(초) 구간별 (허탕 확률, 후보 목록)
TIERS = (
    (8,    0.30, ["boot", "can", "weed", "minnow"]),
    (45,   0.20, ["minnow", "loach", "frog", "crucian", "crucian"]),
    (180,  0.15, ["crucian", "carp", "catfish", "loach", "terrapin"]),
    (600,  0.10, ["carp", "catfish", "snakehead", "terrapin", "big_carp"]),
    (None, 0.05, ["big_carp", "snakehead", "mandarin", "carp", "catfish"]),
)
RARE_CHANCE = 0.02       # 시간과 무관한 보너스
RARE = ["ring", "coin", "turtle", "mandarin"]
LEGEND_CHANCE = 0.003


def roll(duration: float, rng: Optional[random.Random] = None) -> Optional[str]:
    """잡힌 것의 id, 허탕이면 None."""
    rng = rng or random.Random()
    r = rng.random()
    if r < LEGEND_CHANCE:
        return "dragon"
    if r < LEGEND_CHANCE + RARE_CHANCE:
        return rng.choice(RARE)
    for limit, miss, pool in TIERS:
        if limit is None or duration < limit:
            if rng.random() < miss:
                return None
            return rng.choice(pool)
    return None


def name(item: str, lang: str) -> str:
    ko, en, _ = ITEMS.get(item, (item, item, "common"))
    return ko if lang == "ko" else en


def rarity(item: str) -> str:
    return ITEMS.get(item, ("", "", "common"))[2]


BIG_FISH = {"big_carp", "snakehead", "mandarin"}
TREASURE = {"ring", "coin", "turtle", "dragon"}


def line_kind(item: Optional[str]) -> str:
    """잡은 것에 맞는 멘트 종류: miss / junk / catch / big / rare."""
    if item is None:
        return "miss"
    if item in TREASURE:
        return "rare"
    if item in BIG_FISH:
        return "big"
    return "junk" if rarity(item) == "junk" else "catch"


# ── 상태 파일 연동 ───────────────────────────────────────────────────
def start(data: dict, session_id: str, now: float) -> None:
    s = data.setdefault("sessions", {}).setdefault(session_id, {})
    s["fishing_since"] = int(now)
    s.pop("last_catch", None)


def finish(data: dict, session_id: str, now: float, rng: Optional[random.Random] = None) -> Optional[dict]:
    """응답이 끝났다. 낚시 중이었으면 결과를 정하고 도감에 적는다. 결과 dict 또는 None(낚시 중 아님)."""
    s = (data.get("sessions") or {}).get(session_id)
    if not s or "fishing_since" not in s:
        return None
    since = s.pop("fishing_since")
    dur = max(0.0, now - float(since))
    if dur < MIN_FISHING:
        return None
    item = roll(dur, rng)
    result = {"item": item, "sec": int(dur), "at": int(now)}
    s["last_catch"] = result
    if item:
        album = data.setdefault("album", {})
        entry = album.setdefault(item, {"n": 0, "first": int(now), "best_sec": 0})
        entry["n"] += 1
        entry["best_sec"] = max(entry["best_sec"], int(dur))
    return result


def status(data: dict, session_id: Optional[str], now: float) -> Optional[dict]:
    """상태줄용: {'mode': 'fishing', 'sec': n} | {'mode': 'catch', 'item': id|None, 'sec': n} | None."""
    if not session_id:
        return None
    s = (data.get("sessions") or {}).get(session_id) or {}
    since = s.get("fishing_since")
    if isinstance(since, (int, float)) and now - since >= MIN_FISHING:
        return {"mode": "fishing", "sec": int(now - since)}
    last = s.get("last_catch")
    if isinstance(last, dict) and 0 <= now - last.get("at", 0) <= CATCH_SHOW:
        return {"mode": "catch", "item": last.get("item"), "sec": int(last.get("sec", 0))}
    return None


def album_lines(data: dict, lang: str) -> list[str]:
    album = data.get("album") or {}
    total = sum(e.get("n", 0) for e in album.values())
    out = []
    if lang == "ko":
        out.append(f"🎣 목격 도감 — {len(album)}종 / {total}마리")
    else:
        out.append(f"🎣 Album — {len(album)} kinds / {total} caught")
    order = sorted(album, key=lambda k: (["junk", "common", "uncommon", "rare", "legend"].index(rarity(k)), -album[k]["n"]))
    for item in order:
        e = album[item]
        first = time.strftime("%m/%d", time.localtime(e.get("first", 0)))
        m, sec = divmod(int(e.get("best_sec", 0)), 60)
        best = f"{m}분 {sec}초" if lang == "ko" else f"{m}m{sec:02d}s"
        star = {"junk": "·", "common": "★", "uncommon": "★★", "rare": "★★★", "legend": "★★★★"}[rarity(item)]
        if lang == "ko":
            out.append(f"  {star:<5} {name(item, lang):<8} ×{e['n']:<3} 처음 {first}  최장 {best}")
        else:
            out.append(f"  {star:<5} {name(item, lang):<18} ×{e['n']:<3} first {first}  longest {best}")
    unseen = len(ITEMS) - len(album)
    out.append(f"  아직 못 본 것: {unseen}종" if lang == "ko" else f"  not yet seen: {unseen}")
    return out
