"""~/.claude/settings.json에 statusLine 항목을 안전하게 넣고 뺀다.

- 기존 설정의 다른 키는 절대 건드리지 않는다.
- 바꾸기 전에 settings.json.bak-<시각> 백업을 남긴다.
- JSON이 깨져 있으면 아무것도 쓰지 않고 멈춘다.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

COMMAND = "cc-usage-line"


class SettingsError(Exception):
    pass


def settings_path() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "settings.json"


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise SettingsError(f"{path} 가 올바른 JSON이 아니라서 수정하지 않았습니다: {e}") from e
    if not isinstance(data, dict):
        raise SettingsError(f"{path} 의 최상위가 객체({{}})가 아니라서 수정하지 않았습니다.")
    return data


def _backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    dest = path.with_name(f"{path.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(path, dest)
    return dest


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)  # 중간에 끊겨도 반쯤 쓴 파일이 남지 않게


def install(path: Path | None = None, force: bool = False) -> str:
    path = path or settings_path()
    data = _load(path)
    new = {"type": "command", "command": COMMAND, "padding": 0}
    current = data.get("statusLine")

    if current == new:
        return "이미 설치되어 있습니다."
    if current and not force:
        raise SettingsError(
            f"이미 다른 statusLine이 설정되어 있습니다: {json.dumps(current, ensure_ascii=False)}\n"
            "덮어쓰려면 `cc-usage-line install --force` 를 실행하세요 (백업은 남습니다)."
        )

    backup = _backup(path)
    data["statusLine"] = new
    _write(path, data)
    msg = f"{path} 에 statusLine을 추가했습니다."
    if backup:
        msg += f"\n백업: {backup}"
    return msg


def uninstall(path: Path | None = None) -> str:
    path = path or settings_path()
    data = _load(path)
    current = data.get("statusLine")
    if not isinstance(current, dict) or current.get("command") != COMMAND:
        return "cc-usage-line 이 설정되어 있지 않아 아무것도 바꾸지 않았습니다."
    backup = _backup(path)
    del data["statusLine"]
    _write(path, data)
    return f"{path} 에서 statusLine을 제거했습니다.\n백업: {backup}"
