"""캐릭터 팩 로더.

팩 하나 = 폴더 하나:
    characters/<name>/character.json   메타데이터, 팔레트, 장면(scenes), 멘트(lines)
    characters/<name>/<sprite>.txt     스프라이트. 한 줄이 픽셀 한 줄, 글자는 팔레트 키, '.'은 투명

엔진(buddy.py)은 캐릭터가 누구인지 모른다. 이 모듈이 돌려주는 Character만 본다.
새 캐릭터는 폴더를 하나 추가하면 끝이다 — 코드를 건드릴 필요가 없다.

장면(scenes) 문법 — 기분별로 1초 단위 프레임 목록:
    "walk_in"  / "walk_out"            : 'stand'/'step'을 번갈아 왼쪽 끝에서 게이지 앞까지 (또는 반대로) 걷기
    [sprite, position, poked?, flip?]  : position은 "home"(왼쪽 끝) 또는 "far"(게이지 앞),
                                         poked가 true면 그 프레임에 게이지를 친다,
                                         flip이 true면 좌우 반전 (왼쪽을 본다)
    sprite "poke"는 치는 게이지에 따라 'poke_hi'(위) / 'poke_lo'(아래)로 바뀐다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Optional

DEFAULT = "grandpa"
REQUIRED_SPRITES = ("stand", "step", "poke_hi", "poke_lo")
MOODS = ("calm", "worry", "tight", "panic", "empty", "sleep", "waiting", "idle")
OPTIONAL_MOODS = ("fishing", "catch", "compacting", "compacted")  # 장면이 있는 팩만


class CharacterError(Exception):
    pass


@dataclass
class Character:
    name: str
    display: dict
    width: int
    height: int
    palette: dict               # 글자 → (r, g, b)
    sprites: dict               # 이름 → 줄 목록
    scenes: dict                # 기분 → 프레임 명세
    lines: dict                 # 언어 → 기분/잔소리 → 멘트 목록
    author: str = ""
    path: Optional[Path] = None
    _flipped: dict = field(default_factory=dict, repr=False)

    @property
    def rows(self) -> int:
        return self.height // 2

    def sprite(self, name: str, flip: bool = False) -> list[str]:
        s = self.sprites[name]
        if not flip:
            return s
        if name not in self._flipped:
            self._flipped[name] = [row[::-1] for row in s]
        return self._flipped[name]

    def line_table(self, lang: str) -> dict:
        return self.lines.get(lang) or self.lines.get("en") or next(iter(self.lines.values()), {})


def _pack_dir(name: str) -> Path:
    if "/" in name or "\\" in name or name.startswith("."):
        raise CharacterError(f"캐릭터 이름이 이상합니다: {name!r}")
    base = resources.files(__package__)
    p = Path(str(base)) / name
    if not (p / "character.json").exists():
        raise CharacterError(f"캐릭터 '{name}' 을 찾을 수 없습니다. 있는 것: {', '.join(available())}")
    return p


def available() -> list[str]:
    base = Path(str(resources.files(__package__)))
    return sorted(p.name for p in base.iterdir() if (p / "character.json").exists())


def load(name: str = DEFAULT) -> Character:
    d = _pack_dir(name)
    try:
        meta = json.loads((d / "character.json").read_text(encoding="utf-8"))
    except ValueError as e:
        raise CharacterError(f"{d / 'character.json'} 이 올바른 JSON이 아닙니다: {e}") from e

    w, h = meta.get("size", [10, 8])
    if h % 2:
        raise CharacterError(f"{name}: 스프라이트 높이는 짝수여야 합니다 (반블록 한 칸 = 픽셀 2줄)")
    palette = {k: tuple(v) for k, v in meta.get("palette", {}).items()}

    sprites = {}
    for f in d.glob("*.txt"):
        rows = [r.rstrip("\n") for r in f.read_text(encoding="utf-8").splitlines() if r.strip()]
        if len(rows) != h or any(len(r) != w for r in rows):
            raise CharacterError(f"{f.name}: {w}x{h} 이어야 합니다 (지금 {len(rows[0]) if rows else 0}x{len(rows)})")
        bad = set("".join(rows)) - set(palette) - {"."}
        if bad:
            raise CharacterError(f"{f.name}: 팔레트에 없는 글자 {sorted(bad)}")
        sprites[f.stem] = rows
    missing = [s for s in REQUIRED_SPRITES if s not in sprites]
    if missing:
        raise CharacterError(f"{name}: 필수 스프라이트가 없습니다: {missing}")

    scenes = meta.get("scenes", {})
    for mood in MOODS:
        if mood not in scenes and mood != "tight":  # tight는 worry 장면을 쓴다
            raise CharacterError(f"{name}: scenes에 '{mood}' 가 없습니다")

    return Character(
        name=name, display=meta.get("display", {}), width=w, height=h, palette=palette,
        sprites=sprites, scenes=scenes, lines=meta.get("lines", {}),
        author=meta.get("author", ""), path=d,
    )
