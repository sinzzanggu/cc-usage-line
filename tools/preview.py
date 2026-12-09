"""버디 애니메이션을 GIF로 미리보기 (개발용, Pillow 필요).

실제 상태줄과 같은 Canvas를 그대로 그림으로 옮기므로, 여기서 보이는 배치가 터미널에서도 같다.

    uv run --with pillow python tools/preview.py --font /path/to/CJK-font.ttc -o docs/buddy.gif
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cc_usage_line import characters  # noqa: E402
from cc_usage_line.buddy import DIM, GREEN, RED, YELLOW, Gauge, render_buddy, timeline, layout  # noqa: E402

# 미리보기에선 멘트에 들어갈 값을 고정해서 보여준다
INFO = {
    "worry": {"proj": "92", "ctx": "84"},
    "panic": {"gap": "1시간 10분", "ctx": "97"},
    "empty": {"reset": "42분 뒤"},
    "catch": {"catch": "잉어", "catch_id": "carp"},
}

ALBUM = {"crucian": {"n": 4}, "loach": {"n": 2}, "boot": {"n": 1}, "mandarin": {"n": 1}, "carp": {"n": 1}}
AQUARIUM = {
    "default": {"album": ALBUM, "new": None, "new_name": "", "total_kinds": 17},
    "catch": {"album": ALBUM, "new": "carp", "new_name": "잉어", "total_kinds": 17},
}

CW, CH = 9, 18
BG = (30, 30, 46)

# (기분, 게이지, 5h를 치는지, 잔소리, ctx%)
SCENES = [
    ("calm", (Gauge("5h", 30, GREEN, "2h29m"), Gauge("7d", 22, GREEN, "Fri 03:01")), True, (), 35),
    ("worry", (Gauge("5h", 55, YELLOW, "2h10m"), Gauge("7d", 48, GREEN, "Fri 03:01")), True, ("ctx_high",), 84),
    ("panic", (Gauge("5h", 41, GREEN, "3h50m"), Gauge("7d", 81, RED, "Wed 09:00")), False, ("ctx_full",), 97),
    ("fishing", (Gauge("5h", 30, GREEN, "2h29m"), Gauge("7d", 22, GREEN, "Fri 03:01")), True, (), 35),
    ("catch", (Gauge("5h", 30, GREEN, "2h29m"), Gauge("7d", 22, GREEN, "Fri 03:01")), True, (), 35),
    ("compacting", (Gauge("5h", 30, GREEN, "2h29m"), Gauge("7d", 22, GREEN, "Fri 03:01")), True, (), 91),
    ("waiting", (Gauge("5h", 30, GREEN, "2h29m"), Gauge("7d", 22, GREEN, "Fri 03:01")), True, (), 35),
    ("empty", (Gauge("5h", 100, RED, "0h42m"), Gauge("7d", 63, YELLOW, "Wed 09:00")), True, ("rest_4h",), 60),
    ("sleep", (Gauge("5h", None, DIM), Gauge("7d", None, DIM)), True, (), None),
]


def draw(cv, font):
    img = Image.new("RGB", (cv.width * CW, cv.rows * CH), BG)
    d = ImageDraw.Draw(img)
    for y, row in enumerate(cv.cells):
        for x, c in enumerate(row):
            if c.cont:
                continue
            X, Y = x * CW, y * CH
            if c.bg:
                d.rectangle([X, Y, X + CW - 1, Y + CH - 1], fill=c.bg)
            if c.ch == "▀":
                d.rectangle([X, Y, X + CW - 1, Y + CH // 2 - 1], fill=c.fg)
            elif c.ch == "▄":
                d.rectangle([X, Y + CH // 2, X + CW - 1, Y + CH - 1], fill=c.fg)
            elif c.ch == "█":
                d.rectangle([X, Y + 3, X + CW - 1, Y + CH - 4], fill=c.fg)
            elif c.ch == "░":
                d.rectangle([X, Y + 3, X + CW - 1, Y + CH - 4], fill=c.fg)
            elif c.ch == "▰":
                d.rectangle([X + 1, Y + 5, X + CW - 1, Y + CH - 6], fill=c.fg)
            elif c.ch == "▱":
                d.rectangle([X + 1, Y + 5, X + CW - 1, Y + CH - 6], outline=c.fg)
            elif c.ch == "│":
                d.rectangle([X + CW // 2, Y, X + CW // 2, Y + CH - 1], fill=c.fg)
            elif c.ch.strip():
                d.text((X, Y + 1), c.ch, fill=c.fg, font=font)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", required=True)
    ap.add_argument("--font-index", type=int, default=0)
    ap.add_argument("--lang", default="ko")
    ap.add_argument("--width", type=int, default=64)
    ap.add_argument("-o", "--out", default="buddy.gif")
    ap.add_argument("--scale", type=int, default=2)
    ap.add_argument("--character", default=characters.DEFAULT)
    a = ap.parse_args()
    ch = characters.load(a.character)
    font = ImageFont.truetype(a.font, 15, index=a.font_index)

    x_max, _ = layout(a.width, ch.width)
    longest = max(len(timeline(ch, m, x_max, hi)) for m, _, hi, _, _ in SCENES)
    frames = []
    for t in range(longest):
        panels = [draw(render_buddy(ch, g, m, hi, t, a.width, a.lang, INFO.get(m, {}), None, ex, ctx,
                                    AQUARIUM.get(m, AQUARIUM["default"]) if ctx is not None else None), font)
                  for m, g, hi, ex, ctx in SCENES]
        gap = 10
        img = Image.new("RGB", (panels[0].width + 20, sum(p.height for p in panels) + gap * (len(panels) + 1)), (20, 20, 30))
        y = gap
        for p in panels:
            img.paste(p, (10, y))
            y += p.height + gap
        frames.append(img.resize((img.width * a.scale, img.height * a.scale), Image.NEAREST))
    frames[0].save(a.out, save_all=True, append_images=frames[1:], duration=1000, loop=0)
    print(f"{a.out}: {len(frames)} frames")


if __name__ == "__main__":
    main()
