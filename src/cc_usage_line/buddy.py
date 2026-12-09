"""버디 엔진: 캐릭터 팩(characters/)을 받아 상태줄 4줄을 그린다.

캐릭터가 누구인지는 모른다. 스프라이트·장면·멘트는 전부 Character가 들고 온다.
화면은 '셀' 격자(글자, 글자색, 배경색)로 그린다. 같은 격자를 ANSI로 출력하면 터미널 화면이 되고,
PNG로 그리면 미리보기가 된다 (tools/preview.py). 그래서 미리보기와 실제 화면이 어긋나지 않는다.

애니메이션은 Claude Code의 statusLine.refreshInterval(1초)로 매초 다시 그려지는 것을 이용한다.
프레임은 현재 시각으로 정하므로 상태를 저장할 파일이 필요 없다.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Optional

from .characters import Character

RGB = tuple  # (r, g, b)

# ── 색 ──────────────────────────────────────────────────────────────
TEXT = (205, 214, 244)
DIM = (127, 132, 156)
GREEN, YELLOW, RED = (166, 227, 161), (249, 226, 175), (243, 139, 168)
TRACK = (69, 71, 90)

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

    def sprite(self, x: int, sprite: list[str], palette: dict) -> None:
        """픽셀 2줄을 셀 1줄에 그린다: ▀ = 위 픽셀(글자색) + 아래 픽셀(배경색)."""
        for row in range(0, len(sprite), 2):
            top, bot = sprite[row], sprite[row + 1]
            for i, (t, b) in enumerate(zip(top, bot)):
                cx = x + i
                if not 0 <= cx < self.width:
                    continue
                tc, bc = palette.get(t), palette.get(b)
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


def layout(width: int, sprite_w: int) -> tuple[int, int]:
    """(캐릭터가 걸어갈 수 있는 최대 x, 게이지 시작 x)."""
    gauge_w = 3 + BAR + 6 + 12   # "5h " + 막대 + " 100% " + 메모
    x_max = max(0, min(14, width - sprite_w - gauge_w))
    x_max -= x_max % WALK_STEP
    return x_max, x_max + sprite_w


Frame = tuple  # (스프라이트 줄들, x, 게이지를 쳤는지)


def timeline(char: Character, mood: str, x_max: int, target_hi: bool) -> list[Frame]:
    """캐릭터 팩의 장면 명세를 1초 단위 프레임 목록으로 푼다."""
    spec = char.scenes.get(mood) or char.scenes.get("worry" if mood == "tight" else "calm")
    poke_name = "poke_hi" if target_hi else "poke_lo"
    steps = list(range(0, x_max + 1, WALK_STEP))
    out: list[Frame] = []
    for item in spec:
        if item == "walk_in":
            out += [(char.sprite("step" if i % 2 else "stand"), x, False) for i, x in enumerate(steps)]
        elif item == "walk_out":
            out += [(char.sprite("step" if i % 2 else "stand", flip=True), x, False)
                    for i, x in enumerate(reversed(steps))]
        else:
            name, pos, *rest = item
            poked = bool(rest[0]) if rest else False
            flip = bool(rest[1]) if len(rest) > 1 else False
            if name == "poke":
                name = poke_name
            out.append((char.sprite(name, flip=flip), x_max if pos == "far" else 0, poked))
    return out or [(char.sprite("stand"), 0, False)]


LINE_HOLD = 8  # 멘트는 최소 이 초 동안 유지 (짧은 동작 반복 중에 휙휙 바뀌지 않게)


def pick_line(char: Character, lang: str, mood: str, info: dict, t: int, cycle: int, extras: tuple = ()) -> str:
    """값이 있는 멘트만 골라, 한 동안 같은 멘트를 유지하며 돌아가며 보여준다.
    extras(잔소리 종류)가 있으면 기분 멘트와 잔소리를 번갈아 보여준다."""
    import string

    def needs(s: str) -> set:
        return {f for _, f, _, _ in string.Formatter().parse(s) if f}

    table = char.line_table(lang)
    base = [l for l in table.get(mood, ()) if needs(l) <= info.keys()]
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
    char: Character,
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
    aquarium: Optional[dict] = None,
) -> Canvas:
    x_max, gx = layout(width, char.width)
    frames = timeline(char, mood, x_max, target_hi)
    sprite, x, poked = frames[t % len(frames)]

    cv = Canvas(width, max(char.rows, 4))
    cv.sprite(x, sprite, char.palette)

    info = {k: v for k, v in (info or {}).items() if v}
    line = pick_line(char, lang, line_mood or mood, info, t, len(frames), extras)
    cv.text(x + char.width, 0, "╭ " + line, TEXT)

    if mood == "fishing":
        draw_pond(cv, x + char.width, gx - 1, t)
    elif mood == "catch":
        draw_fish(cv, x + char.width, 1, info.get("catch_id"))

    draw_gauge(cv, gx, 1, gauges[0], poked and target_hi)
    draw_gauge(cv, gx, 2, gauges[1], poked and not target_hi)
    if ctx is not None:
        draw_ctx(cv, gx, 3, ctx)
    if aquarium is not None:
        px = gx + GAUGE_W + 2
        if width - px >= AQUARIUM_MIN:
            draw_aquarium(cv, px, width - px, t, lang, **aquarium)
    return cv


# ── 어항: 게이지 오른쪽 빈 공간. 도감에 있는 종류마다 한 마리씩 헤엄친다 ──────
AQUARIUM_MIN = 24
GAUGE_W = 3 + BAR + 6 + 12
MAX_FISH = 8
NEW_SHOW = 20
GLASS = (69, 71, 90)
NEW_COLOR = (249, 226, 175)

# 희귀도별 (오른쪽 보기, 왼쪽 보기, 속도)
FISH = {
    "common":   ("<><", "><>", 1.0),
    "uncommon": ("<°)><", "><(°>", 0.7),
    "rare":     ("<°)))><", "><(((°>", 0.5),
    "legend":   ("~>=)))><", "><(((=<~", 0.4),
}
FLOOR = {"boot": "∟", "can": "▯", "weed": "ψ", "ring": "○", "coin": "¤"}  # 바닥에 가라앉는 것
SWIM_ART = {"turtle": ("(°)>", "<(°)", 0.3)}                             # 고기 아닌데 헤엄치는 것


def draw_aquarium(cv: Canvas, x0: int, w: int, t: int, lang: str,
                  album: Optional[dict] = None, new: Optional[str] = None, new_name: str = "",
                  total_kinds: int = 0) -> None:
    from .fishing import rarity

    album = album or {}
    hint = "!cc-usage-line album"
    # 유리벽
    for y in range(1, 4):
        cv.text(x0, y, "│", GLASS)
        cv.text(x0 + w - 1, y, "│", GLASS)
    inner_x, inner_w = x0 + 1, w - 2

    if new:
        # 새 식구: 20초 동안 어항 대신 안내
        label = "★ 도감에 새 식구!" if lang == "ko" else "★ New in the album!"
        cv.text(inner_x + 1, 1, label, NEW_COLOR)
        art = FLOOR.get(new) or SWIM_ART.get(new, FISH.get(rarity(new), FISH["common"]))[0]
        cv.text(inner_x + 1, 2, f"{art} {new_name}", NEW_COLOR)
        cv.text(inner_x + 1, 3, f"{len(album)}/{total_kinds} · {hint}", DIM)
        return

    # 물방울 (고기보다 먼저 그려서 고기가 위에 오게)
    if t % 3 == 0:
        cv.text(inner_x + (t * 5) % max(1, inner_w), 1 + (t // 3) % 2, "°", GLASS)
    # 헤엄치는 고기: 종류마다 한 마리, 희귀할수록 크고 느리다
    fish = [k for k in album if k not in FLOOR][:MAX_FISH]
    for i, item in enumerate(fish):
        right, left, speed = SWIM_ART.get(item) or FISH.get(rarity(item), FISH["common"])
        n = len(right)
        span = max(1, inner_w - n)
        period = span * 2
        pos = int((t * speed + i * period / max(1, len(fish))) % period)  # 출발 위치를 고르게 벌린다
        facing_right = pos < span
        x = pos if facing_right else period - pos
        y = 1 + i % 2
        cv.text(inner_x + x, y, right if facing_right else left, WATER)
    # 바닥: 잡동사니 + 도감 수 + 힌트
    junk = "".join(FLOOR[k] for k in album if k in FLOOR)
    bottom = f"{junk} " if junk else ""
    count = f"{len(album)}/{total_kinds}" if total_kinds else ""
    line = f"{bottom}{count} · {hint}" if count else f"{bottom}{hint}"
    if text_width(line) > inner_w:
        line = f"{count} · {hint}" if count else hint
    if text_width(line) > inner_w:
        line = count or ""
    cv.text(inner_x + 1, 3, line, DIM)


WATER = (100, 160, 220)
ROD = (176, 122, 60)
BOBBER = (243, 139, 168)


def draw_pond(cv: Canvas, x0: int, x1: int, t: int) -> None:
    """캐릭터와 게이지 사이 빈 칸이 연못. 2번째 줄에 낚싯줄, 3번째 줄에 물결과 찌."""
    if x1 - x0 < 4:
        return
    tip = x0 + min(5, x1 - x0 - 1)
    cv.text(x0, 2, "─" * (tip - x0) + "╮", ROD)
    wave = "".join("~" if (i + t) % 2 else "-" for i in range(x1 - x0))
    cv.text(x0, 3, wave, WATER)
    bob = "°" if t % 4 else "o"  # 가끔 찌가 까딱
    cv.text(tip, 3, bob, BOBBER)


FISH_ART = {"junk": "~", "common": "<><", "uncommon": "<°)))><", "rare": "<°))))))><", "legend": "~>=)))))><~"}


def draw_fish(cv: Canvas, x: int, y: int, item: Optional[str]) -> None:
    if not item:
        return
    from .fishing import rarity
    cv.text(x, y, FISH_ART.get(rarity(item), "<><"), WATER)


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
