"""~/.claude/settings.json에 statusLine 항목을 안전하게 넣고 뺀다.

- 기존 설정의 다른 키는 절대 건드리지 않는다.
- 바꾸기 전에 settings.json.bak-<시각> 백업을 남긴다.
- JSON이 깨져 있으면 아무것도 쓰지 않고 멈춘다.
- 이미 다른 상태줄이 있으면 --wrap으로 감싸서 같이 쓰고, 제거할 때 원래대로 되돌린다.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import time
from pathlib import Path
from typing import Optional, Sequence

NAME = "cc-usage-line"


class SettingsError(Exception):
    pass


def settings_path() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "settings.json"


def executable() -> str:
    """설치된 실행 파일의 절대경로. PATH에 ~/.local/bin이 없는 환경(IDE 등)에서도 실행되게."""
    found = shutil.which(NAME)
    if not found:
        return NAME
    # resolve()로 심볼릭 링크를 풀면 uv 내부 가상환경 경로가 박혀서 재설치 시 깨질 수 있다.
    # ~/.local/bin 의 링크 경로를 그대로 쓴다.
    # Windows 경로도 슬래시로 바꿔야 Claude Code가 쓰는 bash에서 그대로 동작한다
    return Path(found).absolute().as_posix()


def _split(command: str) -> list[str]:
    try:
        return shlex.split(command)
    except ValueError:
        return command.split()


def is_ours(command: object) -> bool:
    if not isinstance(command, str):
        return False
    tokens = _split(command)
    return bool(tokens) and Path(tokens[0]).stem == NAME


def wrapped_command(command: str) -> Optional[str]:
    """우리 명령이 감싸고 있는 원래 상태줄 명령을 꺼낸다."""
    tokens = _split(command)
    if "--wrap" in tokens:
        i = tokens.index("--wrap")
        if i + 1 < len(tokens):
            return tokens[i + 1]
    return None


def build_command(flags: Sequence[str] = (), wrap: Optional[str] = None, exe: Optional[str] = None) -> str:
    parts = [shlex.quote(exe or executable()), *flags]
    if wrap:
        parts += ["--wrap", shlex.quote(wrap)]
    return " ".join(parts)


BUDDY_REFRESH = 1  # 초. 버디 애니메이션은 매초 다시 그려야 움직인다


def _has_buddy(command: object) -> bool:
    return isinstance(command, str) and "--buddy" in _split(command)


def _apply_refresh(sl: dict, old_command: object) -> dict:
    """버디를 켜면 refreshInterval을 넣고, 우리가 넣었던 것이면 버디를 끌 때 뺀다."""
    if _has_buddy(sl.get("command")):
        sl["refreshInterval"] = BUDDY_REFRESH
    elif _has_buddy(old_command) and sl.get("refreshInterval") == BUDDY_REFRESH:
        sl.pop("refreshInterval")
    return sl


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


def _backup(path: Path) -> Optional[Path]:
    if not path.exists():
        return None
    stem = f"{path.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}"
    dest = path.with_name(stem)
    n = 1
    while dest.exists():  # 같은 초에 두 번 바꿔도 이전 백업을 덮어쓰지 않게
        dest = path.with_name(f"{stem}-{n}")
        n += 1
    shutil.copy2(path, dest)
    return dest


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)  # 중간에 끊겨도 반쯤 쓴 파일이 남지 않게


def _save(path: Path, data: dict, msg: str) -> str:
    backup = _backup(path)
    _write(path, data)
    return msg + (f"\n백업: {backup}" if backup else "")


# ── hooks: 할아버지가 '허락 기다리는 중' / '다 끝남'을 알 수 있게 ─────────────
# (이벤트, matcher, 우리 hook 동작)
HOOK_SPEC = (
    ("Notification", "permission_prompt", "waiting"),
    ("Notification", "idle_prompt", "idle"),
    ("PreToolUse", None, "clear"),
    ("UserPromptSubmit", None, "prompt"),
    ("Stop", None, "stop"),
    ("PreCompact", None, "compact_start"),
    ("PostCompact", None, "compact_end"),
)
HOOK_TIMEOUT = 5


def _is_our_hook(h: object) -> bool:
    return isinstance(h, dict) and is_ours(h.get("command")) and " hook " in f" {h.get('command', '')} "


def _strip_our_hooks(hooks: dict) -> dict:
    """우리 hook 항목만 걷어낸다. 다른 사람의 hook은 그대로."""
    out = {}
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            out[event] = groups
            continue
        kept = []
        for g in groups:
            if not isinstance(g, dict):
                kept.append(g)
                continue
            inner = [h for h in (g.get("hooks") or []) if not _is_our_hook(h)]
            if inner or not g.get("hooks"):
                g2 = dict(g)
                g2["hooks"] = inner
                kept.append(g2)
        if kept:
            out[event] = kept
    return out


def _add_our_hooks(hooks: dict, exe: str) -> dict:
    hooks = _strip_our_hooks(hooks)
    for event, matcher, action in HOOK_SPEC:
        entry = {"type": "command", "command": f"{shlex.quote(exe)} hook {action}", "timeout": HOOK_TIMEOUT}
        group = {"hooks": [entry]}
        if matcher:
            group["matcher"] = matcher
        hooks.setdefault(event, []).append(group)
    return hooks


def install(
    path: Optional[Path] = None,
    flags: Sequence[str] = (),
    force: bool = False,
    wrap: bool = False,
    exe: Optional[str] = None,
    hooks: bool = False,
) -> str:
    path = path or settings_path()
    data = _load(path)
    exe_path = exe or executable()
    hook_msg = ""
    if hooks:
        if not isinstance(data.get("hooks", {}), dict):
            raise SettingsError(f"{path} 의 hooks 가 객체가 아니라서 수정하지 않았습니다.")
        data["hooks"] = _add_our_hooks(dict(data.get("hooks") or {}), exe_path)
        hook_msg = "\nhooks 등록: 권한 허락을 기다리거나 응답이 끝나면 할아버지가 알려줍니다."
    elif isinstance(data.get("hooks"), dict) and any(
        _is_our_hook(h) for gs in data["hooks"].values() if isinstance(gs, list)
        for g in gs if isinstance(g, dict) for h in (g.get("hooks") or [])
    ):
        data["hooks"] = _strip_our_hooks(data["hooks"])
        if not data["hooks"]:
            del data["hooks"]
        hook_msg = "\nhooks 제거: --hooks 없이 설치해서 hook 항목은 뺐습니다."
    current = data.get("statusLine")
    cur_cmd = current.get("command") if isinstance(current, dict) else None

    if isinstance(current, dict) and is_ours(cur_cmd):
        # 우리 것을 다시 설치: 옵션만 갱신하고, 감싸던 명령은 유지
        new = dict(current)
        new["command"] = build_command(flags, wrapped_command(cur_cmd), exe_path)
        _apply_refresh(new, cur_cmd)
        if new == current and not hook_msg:
            return "이미 같은 설정으로 설치되어 있습니다."
        data["statusLine"] = new
        return _save(path, data, f"{path} 의 statusLine 옵션을 갱신했습니다.\n→ {new['command']}" + hook_msg)

    if current and wrap:
        if not isinstance(cur_cmd, str) or not cur_cmd.strip():
            raise SettingsError("기존 statusLine에 command가 없어서 감쌀 수 없습니다. --force를 사용하세요.")
        new = dict(current)  # padding 등 기존 키 보존
        new["command"] = build_command(flags, cur_cmd, exe_path)
        _apply_refresh(new, None)
        data["statusLine"] = new
        return _save(path, data, f"기존 상태줄 뒤에 사용량을 붙이도록 설정했습니다.\n→ {new['command']}" + hook_msg)

    if current and not force:
        raise SettingsError(
            f"이미 다른 statusLine이 설정되어 있습니다: {json.dumps(current, ensure_ascii=False)}\n"
            "  같이 쓰려면:   cc-usage-line install --wrap\n"
            "  덮어쓰려면:   cc-usage-line install --force   (백업은 남습니다)"
        )

    new = {"type": "command", "command": build_command(flags, None, exe_path), "padding": 0}
    _apply_refresh(new, None)
    data["statusLine"] = new
    return _save(path, data, f"{path} 에 statusLine을 추가했습니다.\n→ {new['command']}" + hook_msg)


def _remove_state(settings: Path) -> None:
    try:
        (settings.parent / "cc-usage-line-state.json").unlink()
    except OSError:
        pass


def uninstall(path: Optional[Path] = None) -> str:
    path = path or settings_path()
    data = _load(path)
    current = data.get("statusLine")
    cur_cmd = current.get("command") if isinstance(current, dict) else None
    had_hooks = False
    if isinstance(data.get("hooks"), dict):
        stripped = _strip_our_hooks(data["hooks"])
        had_hooks = stripped != data["hooks"]
        if had_hooks:
            data["hooks"] = stripped
            if not stripped:
                del data["hooks"]
    if not is_ours(cur_cmd):
        if had_hooks:
            return _save(path, data, "hook 항목을 제거했습니다.")
        return "cc-usage-line 이 설정되어 있지 않아 아무것도 바꾸지 않았습니다."
    _remove_state(path)

    original = wrapped_command(cur_cmd)
    if original:
        restored = dict(current)
        restored["command"] = original
        _apply_refresh(restored, cur_cmd)
        data["statusLine"] = restored
        return _save(path, data, f"원래 상태줄로 되돌렸습니다.\n→ {original}")

    del data["statusLine"]
    return _save(path, data, f"{path} 에서 statusLine을 제거했습니다.")
