"""상태줄을 돌아다니며 사용량 게이지를 지팡이로 톡톡 치는 도트 할아버지.

화면은 '셀' 격자(글자, 글자색, 배경색)로 그린다. 같은 격자를 ANSI로 출력하면 터미널 화면이 되고,
PNG로 그리면 미리보기가 된다 (tools/preview.py). 그래서 미리보기와 실제 화면이 어긋나지 않는다.

애니메이션은 Claude Code의 statusLine.refreshInterval(1초)로 매초 다시 그려지는 것을 이용한다.
프레임은 현재 시각으로 정하므로 상태를 저장할 파일이 필요 없다.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Optional

RGB = tuple  # (r, g, b)

# ── 색 ──────────────────────────────────────────────────────────────
TEXT = (205, 214, 244)
DIM = (127, 132, 156)
GREEN, YELLOW, RED = (166, 227, 161), (249, 226, 175), (243, 139, 168)
TRACK = (69, 71, 90)

PALETTE = {
    "H": (235, 235, 235),  # 흰 머리·수염
    "S": (241, 194, 160),  # 피부
    "s": (214, 160, 128),  # 코·감은 눈
    "G": (70, 60, 60),     # 눈(안경)
    "K": (150, 104, 72),   # 갈색 조끼
    "k": (120, 82, 56),    # 조끼 단추줄
    "W": (240, 236, 220),  # 셔츠 소매
    "P": (78, 78, 104),    # 바지
    "F": (60, 48, 44),     # 신발
    "C": (176, 122, 60),   # 지팡이
    "R": (255, 120, 120),  # 화나서 빨개진 볼
    "D": (126, 200, 255),  # 땀
}

# ── 스프라이트: 10x8 픽셀 = 터미널 10칸 x 4줄, 오른쪽을 봄 ─────────────
STAND = [
    "...SSSS...",
    "..HSSSSH..",
    "..HSGSGs..",
    "...HHHHH..",
    "..KKkKKW..",
    "..KKkKKSC.",
    "...P..P.C.",
    "...F..F.C.",
]
STEP = [
    "...SSSS...",
    "..HSSSSH..",
    "..HSGSGs..",
    "...HHHHH..",
    "..KKkKKW..",
    "..KKkKKSC.",
    "..P....PC.",
    "..F....FC.",
]
POKE_HI = [  # 위쪽(5h) 게이지를 찌름: 지팡이가 3번째 픽셀줄 = 터미널 2번째 줄 아래칸
    "...SSSS...",
    "..HSSSSH..",
    "..HSGSGs..",
    "...HHHHSCC",
    "..KKkKKS..",
    "..KKkKK...",
    "...P..P...",
    "...F..F...",
]
POKE_LO = [  # 아래쪽(7d) 게이지를 찌름
    "...SSSS...",
    "..HSSSSH..",
    "..HSGSGs..",
    "...HHHHH..",
    "..KKkKKW..",
    "..KKkKKSCC",
    "...P..P...",
    "...F..F...",
]
SWEAT = [
    "...SSSS.D.",
    "..HSSSSH..",
    "..HSGSGsD.",
    "...HHHHH..",
    "..KKkKKW..",
    "..KKkKKSC.",
    "...P..P.C.",
    "...F..F.C.",
]
ANGRY = [  # 지팡이 번쩍
    "...SSSS.C.",
    "..HSSSSHC.",
    "..HRGSGRC.",
    "...HHHHHC.",
    "..KKkKKSC.",
    "..KKkKK...",
    "...P..P...",
    "...F..F...",
]
DOZE = [  # 앉아서 꾸벅
    "..........",
    "...SSSS...",
    "..HSSSSH..",
    "..HSssss..",
    "...HHHHH..",
    "..KKkKKKW.",
    "..PPPPPPC.",
    "..FF..FFC.",
]
NOD = [  # 꾸벅 (고개 숙임)
    "..........",
    "..........",
    "...SSSS...",
    "..HSssssH.",
    "...HHHHH..",
    "..KKkKKKW.",
    "..PPPPPPC.",
    "..FF..FFC.",
]
SPRITE_W, SPRITE_H = 10, 8
ROWS = SPRITE_H // 2


def flip(sprite: list[str]) -> list[str]:
    return [row[::-1] for row in sprite]


# ── 멘트 ────────────────────────────────────────────────────────────
LINES = {
    "ko": {
        "calm":  ["허허, 아직 넉넉하구먼", "천천히들 하게나", "오늘도 열심이구먼", "차 한잔 하고 하게"],
        "worry": ["어허… 좀 빨리 닳는구먼", "이 속도면 리셋 땐 {proj}%쯤이겠구먼", "쉬엄쉬엄 하게, 쉬엄쉬엄", "허리 좀 펴고 하게"],
        "tight": ["아슬아슬하구먼… 리셋 {gap} 전에 바닥나겠어", "조금만 늦추면 버티겠구먼", "쉬엄쉬엄 하게, 쉬엄쉬엄"],
        "panic": ["이 속도면 리셋보다 {gap} 먼저 바닥나!", "이놈아! 리셋 {gap} 전에 다 쓰겠다!", "멈춰! 좀 쉬었다 하게!"],
        "empty": ["다 썼구먼… 리셋은 {reset}", "오늘은 여기까지 하세나"],
        "sleep": ["zzZ…", "드르렁… zzZ"],
        "waiting": ["이놈아! 허락 기다리고 있잖아!", "여기 좀 보게! 물어보고 있구먼!"],
        "idle": ["다 끝났구먼, 뭐 하고 있나", "답 나왔네, 읽어보게"],
        # 잔소리: 기분 멘트 사이사이에 끼어든다
        "ctx_high": ["대화가 길구먼, /compact 한번 하게", "기억이 {ctx}%나 찼어, 정리 좀 하게"],
        "ctx_full": ["꽉 찼구먼! /compact 하게!", "{ctx}%야, 곧 앞 얘기 까먹겠다!"],
        "rest_2h": ["두 시간째구먼, 물이라도 마시게", "일어나서 기지개 좀 켜게"],
        "rest_4h": ["네 시간째야… 허리 생각도 좀 하게", "밥은 먹었나? 좀 쉬게"],
    },
    "en": {
        "calm":  ["Plenty left, sonny", "No rush, no rush", "Hard at work, eh?", "Time for some tea"],
        "worry": ["Hmm, burning fast…", "You'll be at ~{proj}% by reset", "Easy now, easy", "Stretch your back"],
        "tight": ["Cutting it close… out {gap} before reset", "Ease up a bit and you'll make it", "Easy now, easy"],
        "panic": ["You'll run dry {gap} before reset!", "Empty {gap} before reset, sonny!", "Stop! Take a break!"],
        "empty": ["All gone… resets {reset}", "That's it for today"],
        "sleep": ["zzZ…", "*snore* zzZ"],
        "waiting": ["Hey! It's asking you something!", "Over here! Permission needed!"],
        "idle": ["It's done, sonny. Go read it", "Answer's ready, what are you doing?"],
        "ctx_high": ["Long chat… run /compact", "Memory's {ctx}% full, tidy up"],
        "ctx_full": ["It's full! Run /compact!", "{ctx}%! It'll forget the start!"],
        "rest_2h": ["Two hours in. Drink some water", "Stand up and stretch, sonny"],
        "rest_4h": ["Four hours… think of your back", "Have you eaten? Take a break"],
    },
}


# ── 셀 캔버스 ───────────────────────────────────────────────────────
@dataclass
class Cell:
    ch: str = " "
    fg: Optional[RGB] = None
    bg: Optional[RGB] = None
    cont: bool = False  # 앞 칸의 전각 글자가 차지한 자리


def char_width(ch: str) -> int:
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def text_width(s: str) -> int:
    return sum(char_width(c) for c in s)


class Canvas:
    def __init__(self, width: int, rows: int):
        self.width, self.rows = width, rows
        self.cells = [[Cell() for _ in range(width)] for _ in range(rows)]

    def text(self, x: int, y: int, s: str, fg: RGB = TEXT) -> int:
        for ch in s:
            w = char_width(ch)
            if x + w > self.width:
                break
            if 0 <= x and 0 <= y < self.rows:
                self.cells[y][x] = Cell(ch, fg)
                if w == 2:
                    self.cells[y][x + 1] = Cell("", fg, cont=True)
            x += w
        return x

    def sprite(self, x: int, sprite: list[str]) -> None:
        """픽셀 2줄을 셀 1줄에 그린다: ▀ = 위 픽셀(글자색) + 아래 픽셀(배경색)."""
        for row in range(0, len(sprite), 2):
            top, bot = sprite[row], sprite[row + 1]
            for i, (t, b) in enumerate(zip(top, bot)):
                cx = x + i
                if not 0 <= cx < self.width:
                    continue
                tc, bc = PALETTE.get(t), PALETTE.get(b)
                if tc and bc:
                    self.cells[row // 2][cx] = Cell("▀", tc, bc)
                elif tc:
                    self.cells[row // 2][cx] = Cell("▀", tc)
                elif bc:
                    self.cells[row // 2][cx] = Cell("▄", bc)

    def to_ansi(self) -> list[str]:
        out = []
        for row in self.cells:
            # 오른쪽 빈칸은 잘라낸다
            end = len(row)
            while end > 0 and row[end - 1].ch == " " and row[end - 1].bg is None:
                end -= 1
            # Claude Code는 각 줄의 앞쪽 공백을 잘라낸다 (JS trim은 U+00A0까지 지움).
            # 그러면 할아버지가 늘 왼쪽 끝에 붙어 제자리걸음을 한다.
            # 공백이 아닌 폭 0 글자(U+200B)로 줄을 시작해 앞쪽 공백이 살아남게 한다.
            s, cur = [ZWSP], (None, None)
            for c in row[:end]:
                if c.cont:
                    continue
                if (c.fg, c.bg) != cur:
                    s.append("\033[0m" + _sgr(c.fg, 38) + _sgr(c.bg, 48))
                    cur = (c.fg, c.bg)
                # 앞쪽 공백이 잘려 정렬이 깨지지 않도록 줄바꿈 없는 공백(U+00A0)을 쓴다
                s.append(" " if c.ch == " " else c.ch)
            out.append("".join(s) + "\033[0m")
        return out


ZWSP = "\u200b"


def _sgr(color: Optional[RGB], base: int) -> str:
    return f"\033[{base};2;{color[0]};{color[1]};{color[2]}m" if color else ""


# ── 장면 ────────────────────────────────────────────────────────────
@dataclass
class Gauge:
    label: str
    pct: Optional[float]
    color: RGB
    note: str = ""   # 리셋 시간 등


# 예상치가 100%를 살짝 넘는 정도는 오차 범위라 '위험'으로 치지 않는다 (100~110%는 '주의')
PANIC_AT = 110


def mood_for(projected: Optional[float], used: float) -> str:
    if used >= 99:
        return "empty"
    if projected is None:
        projected = used  # 창이 막 시작해 예측이 없으면 현재 사용률로
    if projected >= PANIC_AT:
        return "panic"
    if projected >= 80:
        return "worry"
    return "calm"


BAR = 10
WALK_STEP = 2


def layout(width: int) -> tuple[int, int]:
    """(할아버지가 걸어갈 수 있는 최대 x, 게이지 시작 x)."""
    gauge_w = 3 + BAR + 6 + 12   # "5h " + 막대 + " 100% " + 메모
    x_max = max(0, min(14, width - SPRITE_W - gauge_w))
    x_max -= x_max % WALK_STEP
    return x_max, x_max + SPRITE_W


def timeline(mood: str, x_max: int, target_hi: bool) -> list[tuple[list[str], int, bool]]:
    """(스프라이트, x, 게이지를 쳤는지) 목록. 한 칸 = 1초."""
    poke = POKE_HI if target_hi else POKE_LO
    steps = list(range(0, x_max + 1, WALK_STEP))
    walk_in = [(STEP if i % 2 else STAND, x, False) for i, x in enumerate(steps)]
    walk_out = [(flip(STEP if i % 2 else STAND), x, False) for i, x in enumerate(reversed(steps))]

    if mood == "sleep":
        return [(DOZE, 0, False), (DOZE, 0, False), (NOD, 0, False), (NOD, 0, False)]
    if mood == "waiting":  # 게이지 옆에서 지팡이를 번쩍번쩍
        return [(ANGRY, x_max, False), (STAND, x_max, False)]
    if mood == "idle":     # 왼쪽에서 이쪽을 보며 서성
        return [(STAND, 0, False), (flip(STAND), 0, False), (flip(STAND), 0, False), (STAND, 0, False)]
    if mood == "empty":
        return [(DOZE, x_max, False)] * 3 + [(NOD, x_max, False)] * 2
    if mood == "panic":
        return [(ANGRY, x_max, False), (poke, x_max, True)]
    if mood == "worry":
        at = [(poke, x_max, True), (SWEAT, x_max, False), (poke, x_max, True), (SWEAT, x_max, False), (SWEAT, x_max, False)]
        return walk_in + at + walk_out
    at = [(poke, x_max, True), (STAND, x_max, False), (STAND, x_max, False), (STAND, x_max, False)]
    return walk_in + at + walk_out


LINE_HOLD = 8  # 멘트는 최소 이 초 동안 유지 (짧은 동작 반복 중에 휙휙 바뀌지 않게)


def pick_line(lang: str, mood: str, info: dict, t: int, cycle: int, extras: tuple = ()) -> str:
    """값이 있는 멘트만 골라, 한 동안 같은 멘트를 유지하며 돌아가며 보여준다.
    extras(잔소리 종류)가 있으면 기분 멘트와 잔소리를 번갈아 보여준다."""
    import string

    def needs(s: str) -> set:
        return {f for _, f, _, _ in string.Formatter().parse(s) if f}

    table = LINES.get(lang, LINES["en"])
    base = [l for l in table[mood] if needs(l) <= info.keys()]
    nags = [l for key in extras for l in table.get(key, ()) if needs(l) <= info.keys()]
    if not base and not nags:
        return ""
    lines = []
    for i in range(max(len(base), len(nags))):
        if base:
            lines.append(base[i % len(base)])
        if nags:
            lines.append(nags[i % len(nags)])
    period = max(cycle, LINE_HOLD)
    return lines[(t // period) % len(lines)].format(**info)


def draw_gauge(cv: Canvas, x: int, y: int, g: Gauge, poked: bool) -> None:
    if poked:
        x += 1  # 톡 맞으면 한 칸 밀린다
    x = cv.text(x, y, f"{g.label} ", g.color)
    if g.pct is None:
        x = cv.text(x, y, "░" * BAR, TRACK)
        cv.text(x, y, "   --", DIM)
        return
    filled = max(0, min(BAR, round(g.pct / 100 * BAR)))
    x = cv.text(x, y, "█" * filled, g.color)
    x = cv.text(x, y, "░" * (BAR - filled), TRACK)
    x = cv.text(x, y, f" {g.pct:>3.0f}%", g.color)
    if g.note:
        cv.text(x + 1, y, g.note, DIM)


def render_buddy(
    gauges: tuple[Gauge, Gauge],
    mood: str,
    target_hi: bool,
    t: int,
    width: int = 80,
    lang: str = "ko",
    info: Optional[dict] = None,
    line_mood: Optional[str] = None,
    extras: tuple = (),
    ctx: Optional[float] = None,
) -> Canvas:
    x_max, gx = layout(width)
    frames = timeline(mood, x_max, target_hi)
    sprite, x, poked = frames[t % len(frames)]

    cv = Canvas(width, ROWS)
    cv.sprite(x, sprite)

    info = {k: v for k, v in (info or {}).items() if v}
    line = pick_line(lang, line_mood or mood, info, t, len(frames), extras)
    cv.text(x + SPRITE_W, 0, "╭ " + line, TEXT)

    draw_gauge(cv, gx, 1, gauges[0], poked and target_hi)
    draw_gauge(cv, gx, 2, gauges[1], poked and not target_hi)
    if ctx is not None:
        draw_ctx(cv, gx, 3, ctx)
    return cv


CTX_BAR = 6


def draw_ctx(cv: Canvas, x: int, y: int, pct: float) -> None:
    """작은 컨텍스트 게이지: 'ctx ▰▰▰▱▱▱ 48%'. 80%부터 노랑, 95%부터 빨강."""
    pct = max(0.0, min(100.0, pct))
    color = DIM if pct < 80 else (YELLOW if pct < 95 else RED)
    filled = round(pct / 100 * CTX_BAR)
    x = cv.text(x, y, "ctx ", DIM)
    x = cv.text(x, y, "▰" * filled, color)
    x = cv.text(x, y, "▱" * (CTX_BAR - filled), TRACK)
    cv.text(x, y, f" {pct:.0f}%", color)
