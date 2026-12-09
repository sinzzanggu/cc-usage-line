"""로컬 상태 파일: 최근 사용률 샘플과 세션별 대기 상태.

저장하는 것은 숫자 몇 개뿐이다 (시각, 사용률 %, 세션 ID). 네트워크로 나가는 것은 없다.
파일: <CLAUDE_CONFIG_DIR 또는 ~/.claude>/cc-usage-line-state.json

- 샘플은 '최근 속도'로 바닥나는 시점을 계산하는 데 쓴다 (창 시작부터의 평균보다 정확)
- 대기 상태는 Claude Code hook이 기록한다 (권한 허락을 기다리는 중, 응답을 끝내고 쉬는 중)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Optional

RECENT_WINDOW = 30 * 60   # 최근 속도를 계산하는 구간(초)
MIN_SPAN = 10 * 60        # 이보다 짧은 구간의 샘플로는 속도를 내지 않는다 (너무 흔들림)
SAMPLE_EVERY = 30         # 값이 안 바뀌면 이 간격으로만 기록
KEEP = 2 * 3600           # 샘플 보관 기간
STALE_FLAG = 30 * 60      # 이보다 오래된 대기 상태는 무시 (hook이 못 지운 경우 대비)
MAX_SESSIONS = 20


def state_path() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "cc-usage-line-state.json"


def load(path: Optional[Path] = None) -> dict:
    path = path or state_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def save(data: dict, path: Optional[Path] = None) -> None:
    """원자적으로 쓴다. 실패해도 조용히 넘어간다 — 상태줄은 상태 파일 없이도 돌아야 한다."""
    path = path or state_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass


# ── 사용률 샘플 ─────────────────────────────────────────────────────
def record_samples(data: dict, usage: dict[str, float], now: float) -> bool:
    """{'5h': 30.0, '7d': 22.0}를 기록한다. 바뀐 게 있으면 True."""
    samples: dict = data.setdefault("samples", {})
    changed = False
    for label, used in usage.items():
        arr: list = samples.setdefault(label, [])
        # 리셋이 지나 사용률이 떨어졌으면 이전 샘플은 다른 창의 것 → 버린다
        if arr and used < arr[-1][1] - 0.5:
            arr.clear()
        if arr and now - arr[-1][0] < SAMPLE_EVERY and abs(used - arr[-1][1]) < 0.05:
            continue
        arr.append([round(now), round(used, 2)])
        while arr and now - arr[0][0] > KEEP:
            arr.pop(0)
        changed = True
    return changed


def recent_rate(data: dict, label: str, now: float) -> Optional[float]:
    """최근 RECENT_WINDOW 동안의 속도(%/초). 샘플이 모자라면 None."""
    arr = (data.get("samples") or {}).get(label) or []
    window = [s for s in arr if now - s[0] <= RECENT_WINDOW]
    if len(window) < 2:
        return None
    (t0, u0), (t1, u1) = window[0], window[-1]
    if t1 - t0 < MIN_SPAN:
        return None
    return max(0.0, (u1 - u0) / (t1 - t0))


# ── 세션별 대기 상태 (hook이 기록) ────────────────────────────────────
def set_flag(data: dict, session_id: str, flag: str, now: float) -> None:
    sessions: dict = data.setdefault("sessions", {})
    s = sessions.setdefault(session_id, {})
    s.pop("waiting", None)
    s.pop("idle", None)
    s[flag] = int(now)  # 내림: 올림하면 잠깐 '미래'가 되어 무시된다
    # 오래된 세션 정리
    if len(sessions) > MAX_SESSIONS:
        for sid in sorted(sessions, key=lambda k: max(sessions[k].values() or [0]))[:-MAX_SESSIONS]:
            del sessions[sid]


def clear_flags(data: dict, session_id: str) -> None:
    s = (data.get("sessions") or {}).get(session_id)
    if s:
        s.pop("waiting", None)
        s.pop("idle", None)


def get_flag(data: dict, session_id: Optional[str], now: float) -> Optional[str]:
    """'waiting' | 'idle' | None. 오래된 표시는 무시."""
    if not session_id:
        return None
    s = (data.get("sessions") or {}).get(session_id) or {}
    for flag in ("waiting", "idle"):
        ts = s.get(flag)
        if isinstance(ts, (int, float)) and -5 <= now - ts <= STALE_FLAG:  # 시계 오차 약간 허용
            return flag
    return None


# ── 실제 작업 시간 (hook이 프롬프트 시각을 남김) ──────────────────────
BREAK_GAP = 30 * 60   # 프롬프트 사이가 이만큼 비면 '쉬었다'로 보고 다시 센다


def touch_activity(data: dict, session_id: str, now: float) -> None:
    """프롬프트를 보낼 때마다 호출. 쉬었다가 돌아왔으면 작업 시작 시각을 새로 잡는다."""
    sessions: dict = data.setdefault("sessions", {})
    s = sessions.setdefault(session_id, {})
    last = s.get("last_prompt")
    if not isinstance(last, (int, float)) or now - last > BREAK_GAP or "work_start" not in s:
        s["work_start"] = int(now)
    s["last_prompt"] = int(now)
    if len(sessions) > MAX_SESSIONS:
        for sid in sorted(sessions, key=lambda k: sessions[k].get("last_prompt", 0))[:-MAX_SESSIONS]:
            del sessions[sid]


def work_duration(data: dict, session_id: Optional[str], now: float) -> Optional[float]:
    """마지막으로 쉰 뒤로 연속 작업한 시간(초). hook 기록이 없으면 None.
    마지막 프롬프트 뒤로 BREAK_GAP 넘게 지났으면 지금 쉬는 중이니 0."""
    if not session_id:
        return None
    s = (data.get("sessions") or {}).get(session_id) or {}
    start, last = s.get("work_start"), s.get("last_prompt")
    if not isinstance(start, (int, float)) or not isinstance(last, (int, float)):
        return None
    if now - last > BREAK_GAP:
        return 0.0
    return max(0.0, now - start)


# ── 압축 (PreCompact / PostCompact hook) ─────────────────────────────
COMPACT_STALE = 3 * 60   # 끝 신호를 못 받아도 이만큼 지나면 압축 장면을 끝낸다
COMPACTED_SHOW = 20      # 압축 끝을 보여주는 시간


def remember_ctx(data: dict, session_id: Optional[str], ctx: Optional[float]) -> bool:
    """상태줄이 본 마지막 컨텍스트 사용률. 압축 전 값('88%가 …')을 알기 위해. 바뀌면 True."""
    if not session_id or ctx is None:
        return False
    s = data.setdefault("sessions", {}).setdefault(session_id, {})
    v = int(round(ctx))
    if s.get("last_ctx") == v:
        return False
    s["last_ctx"] = v
    return True


def compact_start(data: dict, session_id: str, now: float) -> None:
    s = data.setdefault("sessions", {}).setdefault(session_id, {})
    s["compacting"] = int(now)
    if isinstance(s.get("last_ctx"), int):
        s["compact_from"] = s["last_ctx"]
    s.pop("compacted", None)


def compact_end(data: dict, session_id: str, now: float) -> None:
    s = (data.get("sessions") or {}).get(session_id)
    if not s or "compacting" not in s:
        return
    s.pop("compacting", None)
    s["compacted"] = {"at": int(now), "from": s.pop("compact_from", None)}


def compact_status(data: dict, session_id: Optional[str], now: float, ctx: Optional[float]) -> Optional[dict]:
    """{'mode': 'compacting'} | {'mode': 'compacted', 'from': n|None} | None"""
    if not session_id:
        return None
    s = (data.get("sessions") or {}).get(session_id) or {}
    start = s.get("compacting")
    if isinstance(start, (int, float)) and -5 <= now - start <= COMPACT_STALE:
        frm = s.get("compact_from")
        # 끝 신호를 놓쳤어도 컨텍스트가 크게 줄었으면 끝난 것으로 본다
        if not (isinstance(frm, int) and ctx is not None and ctx < frm - 20):
            return {"mode": "compacting"}
        return {"mode": "compacted", "from": frm}
    done = s.get("compacted")
    if isinstance(done, dict) and 0 <= now - done.get("at", 0) <= COMPACTED_SHOW:
        return {"mode": "compacted", "from": done.get("from")}
    return None


def read_session_id(raw: Any) -> Optional[str]:
    try:
        sid = json.loads(raw).get("session_id") if isinstance(raw, str) else raw.get("session_id")
        return sid if isinstance(sid, str) and sid else None
    except (ValueError, AttributeError):
        return None
