"""Claude Code가 stdin으로 넘겨주는 JSON에서 5시간/주간 한도 사용률을 꺼내 한 줄로 만든다.

네트워크 호출이나 인증 파일 접근은 하지 않는다. 입력 JSON만 사용한다.
"""
from __future__ import annotations

import json
from typing import Any

GREEN, YELLOW, RED, DIM, RESET = "\033[32m", "\033[33m", "\033[31m", "\033[2m", "\033[0m"

WINDOWS = (("5h", "five_hour"), ("7d", "seven_day"))
WAITING = "5h -- │ 7d --"


def color_for(pct: float) -> str:
    """사용률이 50% 미만이면 초록, 80% 미만이면 노랑, 그 이상이면 빨강."""
    if pct < 50:
        return GREEN
    if pct < 80:
        return YELLOW
    return RED


def extract(data: Any) -> dict[str, float]:
    """rate_limits에서 {'5h': 34.0, '7d': 15.0} 형태로 꺼낸다. 없는 창은 빠진다."""
    if not isinstance(data, dict):
        return {}
    rl = data.get("rate_limits")
    if not isinstance(rl, dict):
        return {}
    out: dict[str, float] = {}
    for label, key in WINDOWS:
        win = rl.get(key)
        if not isinstance(win, dict):
            continue
        try:
            out[label] = float(win["used_percentage"])
        except (KeyError, TypeError, ValueError):
            continue
    return out


def render(raw: str, use_color: bool = True) -> str:
    """stdin 원문을 받아 상태줄 문자열을 돌려준다. 어떤 입력에도 예외를 던지지 않는다."""
    try:
        data = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        data = {}

    usage = extract(data)
    if not usage:
        # 세션의 첫 응답 전이거나, 구독(Pro/Max) 계정이 아니면 rate_limits가 비어 있다
        return f"{DIM}{WAITING}{RESET}" if use_color else WAITING

    parts = []
    for label, _ in WINDOWS:
        if label not in usage:
            parts.append(f"{label} --")
            continue
        pct = usage[label]
        text = f"{pct:.0f}%"
        if use_color:
            text = f"{color_for(pct)}{text}{RESET}"
        parts.append(f"{label} {text}")
    return " │ ".join(parts)
