"""Claude Code가 stdin으로 넘겨주는 JSON에서 5시간/주간 한도 사용률을 꺼내 한 줄로 만든다.

네트워크 호출이나 인증 파일 접근은 하지 않는다. 입력 JSON만 사용한다.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

GREEN, YELLOW, RED, DIM, RESET = "\033[32m", "\033[33m", "\033[31m", "\033[2m", "\033[0m"
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

# (표시 이름, JSON 키, 창 길이(초))
WINDOWS = (
    ("5h", "five_hour", 5 * 3600),
    ("7d", "seven_day", 7 * 86400),
)
WAITING = "5h -- │ 7d --"

# 창이 이만큼도 안 지났으면 페이스 예측이 너무 흔들려서 표시하지 않는다
MIN_ELAPSED_FOR_PACE = 0.05


@dataclass
class Window:
    label: str
    used: float                     # 0~100
    resets_at: Optional[float]      # Unix epoch 초
    length: int                     # 창 길이(초)
    recent_rate: Optional[float] = None  # 최근 속도(%/초). 있으면 평균 대신 이걸 쓴다

    def elapsed_fraction(self, now: float) -> Optional[float]:
        """창이 얼마나 지났는지 0~1. 리셋 시각을 모르면 None."""
        if self.resets_at is None:
            return None
        left = self.resets_at - now
        return min(max(1 - left / self.length, 0.0), 1.0)

    def rate(self, now: float) -> Optional[float]:
        """%/초. 최근 속도가 있으면 그것, 없으면 창 시작부터의 평균."""
        if self.recent_rate is not None:
            return self.recent_rate
        frac = self.elapsed_fraction(now)
        if frac is None or frac < MIN_ELAPSED_FOR_PACE:
            return None
        return self.used / (frac * self.length)

    def time_to_empty(self, now: float) -> Optional[float]:
        """지금 속도를 유지하면 몇 초 뒤 100%가 되는지. 리셋 전에 안 바닥나면 None."""
        r = self.rate(now)
        if not r or self.used <= 0:
            return None
        secs = max(0.0, (100 - self.used) / r)
        left = self.resets_at - now if self.resets_at else None
        return secs if left is None or secs < left else None

    def projected(self, now: float) -> Optional[float]:
        """지금 속도를 유지하면 창이 끝날 때 몇 %가 될지."""
        r = self.rate(now)
        if r is None or self.resets_at is None:
            return None
        return self.used + r * max(0.0, self.resets_at - now)


def color_for(pct: float) -> str:
    """사용률이 50% 미만이면 초록, 80% 미만이면 노랑, 그 이상이면 빨강."""
    if pct < 50:
        return GREEN
    if pct < 80:
        return YELLOW
    return RED


def pace_marker(projected: float) -> str:
    """예상 최종 사용률: 80% 미만 🟢, 100% 미만 🟡, 한도 초과 예상 🔴."""
    if projected < 80:
        return "🟢"
    if projected < 100:
        return "🟡"
    return "🔴"


def to_epoch(v: Any) -> Optional[float]:
    """resets_at은 보통 Unix epoch(숫자)지만 ISO 문자열이 와도 처리한다."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def fmt_remaining(epoch: float, now: float) -> str:
    """5시간 창용: 리셋까지 남은 시간 '1h26m'."""
    sec = int(epoch - now)
    if sec <= 0:
        return "now"
    h, m = divmod(sec // 60, 60)
    return f"{h}h{m:02d}m" if h else f"{m}m"


def fmt_weekday(epoch: float, now: float) -> str:
    """7일 창용: 리셋 요일과 시각 'Thu 08:00' (로컬 시간대)."""
    t = datetime.fromtimestamp(epoch)
    return f"{WEEKDAYS[t.weekday()]} {t:%H:%M}"


RESET_FORMAT = {"5h": fmt_remaining, "7d": fmt_weekday}


def fmt_duration(sec: float, lang: str = "en") -> str:
    """버디 멘트용 기간: ko '3시간 20분' / en '3h20m'."""
    m = int(sec // 60)
    d, rem = divmod(m, 24 * 60)
    h, m = divmod(rem, 60)
    if lang == "ko":
        if d:
            return f"{d}일 {h}시간" if h else f"{d}일"
        if h:
            return f"{h}시간 {m}분" if m else f"{h}시간"
        return f"{m}분" if m else "금방"
    if d:
        return f"{d}d{h}h" if h else f"{d}d"
    if h:
        return f"{h}h{m:02d}m"
    return f"{m}m" if m else "moments"


def extract_extras(data: Any) -> dict:
    """컨텍스트 사용률, 세션 길이(초), 세션 ID. 없으면 빠진다."""
    out: dict = {}
    if not isinstance(data, dict):
        return out
    cw = data.get("context_window")
    if isinstance(cw, dict):
        try:
            out["ctx"] = float(cw["used_percentage"])
        except (KeyError, TypeError, ValueError):
            pass
    cost = data.get("cost")
    if isinstance(cost, dict):
        try:
            out["duration"] = float(cost["total_duration_ms"]) / 1000
        except (KeyError, TypeError, ValueError):
            pass
    sid = data.get("session_id")
    if isinstance(sid, str) and sid:
        out["session_id"] = sid
    return out


def extract(data: Any) -> dict[str, Window]:
    """rate_limits에서 창별 데이터를 꺼낸다. 없거나 이상한 창은 빠진다."""
    if not isinstance(data, dict):
        return {}
    rl = data.get("rate_limits")
    if not isinstance(rl, dict):
        return {}
    out: dict[str, Window] = {}
    for label, key, length in WINDOWS:
        win = rl.get(key)
        if not isinstance(win, dict):
            continue
        try:
            used = float(win["used_percentage"])
        except (KeyError, TypeError, ValueError):
            continue
        out[label] = Window(label, used, to_epoch(win.get("resets_at")), length)
    return out


BUDDY_MIN_WIDTH = 50
MOOD_RANK = {"calm": 0, "worry": 1, "panic": 2, "empty": 3}


CTX_HIGH, CTX_FULL = 80, 95
REST_2H, REST_4H = 2 * 3600, 4 * 3600


def render_buddy_lines(windows: dict, now: float, width: int, lang: str, resets: bool,
                       extras_in: Optional[dict] = None, st: Optional[dict] = None,
                       character: Optional[str] = None) -> str:
    from .buddy import DIM as B_DIM
    from .buddy import Gauge, mood_for, render_buddy
    from . import state as S
    from . import characters

    char = characters.load(character or characters.DEFAULT)

    extras_in = extras_in or {}
    st = st if st is not None else {}

    # 최근 속도 (상태 파일의 샘플로)
    for label, w in windows.items():
        w.recent_rate = S.recent_rate(st, label, now)

    gauges, moods = [], {}
    for label, _, _ in WINDOWS:
        w = windows.get(label)
        if w is None:
            gauges.append(Gauge(label, None, B_DIM))
            continue
        note = RESET_FORMAT[label](w.resets_at, now) if (resets and w.resets_at) else ""
        moods[label] = mood_for(w.projected(now), w.used)
        # 버디 모드에선 막대 색도 할아버지와 같은 기준(쓰는 속도)으로 맞춘다
        gauges.append(Gauge(label, w.used, MOOD_COLOR[moods[label]], note))

    if moods:
        worst = max(moods, key=lambda k: MOOD_RANK[moods[k]])
        mood, target_hi = moods[worst], worst == "5h"
        w = windows[worst]
        reset_note = ""
        if w.resets_at:
            if worst == "5h":  # 남은 시간으로: '42분 뒤' / 'in 42m'
                d = fmt_duration(max(0.0, w.resets_at - now), lang)
                reset_note = f"{d} 뒤" if lang == "ko" else f"in {d}"
            else:              # 요일·시각으로: 'Wed 09:00'
                reset_note = fmt_weekday(w.resets_at, now)
    else:
        mood, target_hi, reset_note = "sleep", True, ""

    info, line_mood = {"reset": reset_note}, None
    if moods:
        w = windows[worst]
        eta = w.time_to_empty(now)
        proj = w.projected(now)
        if eta is not None and w.resets_at:
            # 몇 시간 뒤 바닥나는지보다 '리셋보다 얼마나 먼저'가 바로 와닿는다
            info["gap"] = fmt_duration(w.resets_at - now - eta, lang)
            if mood == "worry":
                line_mood = "tight"  # 100~110%: 리셋 직전에 아슬아슬하게 바닥
        elif proj is not None and proj < 100:
            info["proj"] = f"{proj:.0f}"

    # 잔소리거리: 컨텍스트, 세션 길이
    nags: list = []
    ctx = extras_in.get("ctx")
    if ctx is not None:
        info["ctx"] = f"{ctx:.0f}"
        if ctx >= CTX_FULL:
            nags.append("ctx_full")
        elif ctx >= CTX_HIGH:
            nags.append("ctx_high")
    # 실제 작업 시간: hook 기록(프롬프트 간격 30분 넘으면 리셋)이 있으면 그것, 없으면 세션 경과 시간
    dur = S.work_duration(st, extras_in.get("session_id"), now)
    if dur is None:
        dur = extras_in.get("duration")
    if dur is not None:
        if dur >= REST_4H:
            nags.append("rest_4h")
        elif dur >= REST_2H:
            nags.append("rest_2h")

    # 낚시: 프롬프트를 보내고 응답을 기다리는 동안. 한도가 위험해도 낚시는 한다 —
    # 대신 경고 멘트(위험/아슬아슬)를 낚시 멘트 사이에 끼워 넣는다. 소진(100%)이면 낚시 접음
    sid = extras_in.get("session_id")
    if mood != "empty" and "fishing" in char.sprites:
        from . import fishing as F
        f = F.status(st, sid, now)
        if f:
            urgent = line_mood or mood if mood in ("panic", "worry") else None
            if f["mode"] == "fishing":
                mood, line_mood = "fishing", None
            else:
                item = f.get("item")
                mood, line_mood = "catch", F.line_kind(item)
                if item:
                    info["catch"], info["catch_id"] = F.name(item, lang), item
            if urgent:
                nags.insert(0, urgent)  # 경고가 잔소리 맨 앞에: 낚시 멘트와 번갈아 나온다

    # 압축 중/직후: 할아버지가 두루마리를 꾹꾹 눌러 접는다 (낚시보다 우선)
    if "compacting" in char.scenes:
        c = S.compact_status(st, sid, now, ctx)
        if c:
            mood, line_mood, nags = c["mode"], None, []
            frm = c.get("from")
            if c["mode"] == "compacted" and isinstance(frm, int) and ctx is not None and ctx < frm:
                info["ctx_from"] = str(frm)
                if char.line_table(lang).get("compacted_num"):
                    line_mood = "compacted_num"  # 20초뿐이니 숫자 멘트를 확실히 보여준다
            elif "ctx" in info and c["mode"] == "compacted":
                info.pop("ctx")  # 줄어든 걸 아직 모르면 숫자 멘트는 건너뛴다

    # hook이 기록한 대기 상태가 있으면 그게 제일 급하다
    flag = S.get_flag(st, sid, now)
    if flag:
        mood, line_mood, nags = flag, None, []

    # 오른쪽 어항: 도감 (새 종류를 잡은 직후 20초는 NEW 안내)
    aquarium = None
    if "fishing" in char.sprites:
        from . import fishing as F
        from .buddy import NEW_SHOW
        album = st.get("album") or {}
        new = next((k for k, e in album.items()
                    if e.get("n") == 1 and 0 <= now - e.get("first", 0) <= NEW_SHOW), None)
        aquarium = {"album": album, "new": new, "new_name": F.name(new, lang) if new else "",
                    "total_kinds": len(F.ITEMS)}

    cv = render_buddy(char, tuple(gauges), mood, target_hi, int(now), width, lang, info, line_mood,
                      tuple(nags), ctx, aquarium)
    return "\n".join(cv.to_ansi())


MOOD_COLOR = {
    "calm": (166, 227, 161),   # 초록
    "worry": (249, 226, 175),  # 노랑
    "panic": (243, 139, 168),  # 빨강
    "empty": (243, 139, 168),
}


def render(
    raw: str,
    use_color: bool = True,
    resets: bool = False,
    pace: bool = False,
    now: Optional[float] = None,
    buddy: bool = False,
    width: int = 80,
    lang: str = "en",
    use_state: bool = True,
    state_path=None,
    demo_state: Optional[dict] = None,
    character: Optional[str] = None,
) -> str:
    """stdin 원문을 받아 상태줄 문자열을 돌려준다. 어떤 입력에도 예외를 던지지 않는다."""
    now = time.time() if now is None else now
    try:
        data = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        data = {}

    windows = extract(data)

    # 버디는 트루컬러가 필요하고 화면도 넓어야 한다. 아니면 한 줄 표시로 돌아간다
    if buddy and use_color and width >= BUDDY_MIN_WIDTH:
        try:
            from . import state as S
            st = S.load(state_path) if use_state else (demo_state or {})
            extras = extract_extras(data)
            if use_state:
                dirty = S.record_samples(st, {k: w.used for k, w in windows.items()}, now)
                dirty = S.remember_ctx(st, extras.get("session_id"), extras.get("ctx")) or dirty
                if dirty:
                    S.save(st, state_path)
            return render_buddy_lines(windows, now, width, lang, resets, extras, st, character)
        except Exception:
            pass  # 버디가 실패해도 사용량 표시는 계속 나와야 한다
    if not windows:
        # 세션의 첫 응답 전이거나, 구독(Pro/Max) 계정이 아니면 rate_limits가 비어 있다
        return f"{DIM}{WAITING}{RESET}" if use_color else WAITING

    parts = []
    for label, _, _ in WINDOWS:
        w = windows.get(label)
        if w is None:
            parts.append(f"{label} --")
            continue

        pct = f"{w.used:.0f}%"
        s = f"{label} {color_for(w.used)}{pct}{RESET}" if use_color else f"{label} {pct}"

        if pace:
            proj = w.projected(now)
            if proj is not None:
                s += f" {pace_marker(proj)}"

        if resets and w.resets_at is not None:
            r = f"({RESET_FORMAT[label](w.resets_at, now)})"
            s += f" {DIM}{r}{RESET}" if use_color else f" {r}"

        parts.append(s)
    return " │ ".join(parts)
