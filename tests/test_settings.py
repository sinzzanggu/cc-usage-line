import json

import pytest

from cc_usage_line.settings import SettingsError, install, is_ours, uninstall, wrapped_command

EXE = "/home/u/.local/bin/cc-usage-line"


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def cmd(p):
    return read(p)["statusLine"]["command"]


def test_install_creates_file_with_absolute_path(tmp_path):
    p = tmp_path / ".claude" / "settings.json"
    install(p, exe=EXE)
    assert cmd(p) == EXE


def test_install_with_flags(tmp_path):
    p = tmp_path / "settings.json"
    install(p, flags=["--resets", "--pace"], exe=EXE)
    assert cmd(p) == f"{EXE} --resets --pace"


def test_install_keeps_other_keys_and_backs_up(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"model": "opus", "permissions": {"allow": ["Bash(ls)"]}}))
    install(p, exe=EXE)
    data = read(p)
    assert data["model"] == "opus"
    assert data["permissions"] == {"allow": ["Bash(ls)"]}
    assert len(list(tmp_path.glob("settings.json.bak-*"))) == 1


def test_install_refuses_to_overwrite_other_statusline(tmp_path):
    p = tmp_path / "settings.json"
    original = {"statusLine": {"type": "command", "command": "my-script.sh"}}
    p.write_text(json.dumps(original))
    with pytest.raises(SettingsError):
        install(p, exe=EXE)
    assert read(p) == original
    install(p, force=True, exe=EXE)
    assert cmd(p) == EXE


def test_install_refuses_broken_json(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text("{ broken")
    with pytest.raises(SettingsError):
        install(p, exe=EXE)
    assert p.read_text() == "{ broken"


def test_install_is_idempotent(tmp_path):
    p = tmp_path / "settings.json"
    install(p, exe=EXE)
    assert "이미" in install(p, exe=EXE)


def test_upgrade_from_v01_bare_command(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"statusLine": {"type": "command", "command": "cc-usage-line", "padding": 0}}))
    install(p, flags=["--pace"], exe=EXE)  # --force 없이도 우리 것이면 갱신
    assert cmd(p) == f"{EXE} --pace"


def test_wrap_and_restore(tmp_path):
    p = tmp_path / "settings.json"
    original = {"type": "command", "command": "python3 ~/.claude/statusline.py", "padding": 1}
    p.write_text(json.dumps({"model": "opus", "statusLine": original}))

    install(p, wrap=True, flags=["--resets"], exe=EXE)
    sl = read(p)["statusLine"]
    assert sl["padding"] == 1
    assert is_ours(sl["command"])
    assert wrapped_command(sl["command"]) == original["command"]

    # 옵션만 바꿔 재설치해도 감싼 명령은 유지
    install(p, flags=["--pace"], exe=EXE)
    assert wrapped_command(cmd(p)) == original["command"]
    assert "--pace" in cmd(p)

    uninstall(p)
    assert read(p) == {"model": "opus", "statusLine": original}


def test_wrap_with_quotes_in_original(tmp_path):
    p = tmp_path / "settings.json"
    weird = "bash -c 'echo \"hi there\"'"
    p.write_text(json.dumps({"statusLine": {"type": "command", "command": weird}}))
    install(p, wrap=True, exe=EXE)
    assert wrapped_command(cmd(p)) == weird


def test_exe_path_with_spaces(tmp_path):
    p = tmp_path / "settings.json"
    exe = "C:/Users/My Name/.local/bin/cc-usage-line.exe"
    install(p, wrap=False, exe=exe, flags=["--pace"])
    assert is_ours(cmd(p))
    uninstall(p)
    assert "statusLine" not in read(p)


def test_backups_never_overwrite_each_other(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"statusLine": {"command": "first"}}))
    install(p, wrap=True, exe=EXE)
    uninstall(p)
    install(p, wrap=True, exe=EXE)
    backups = sorted(tmp_path.glob("settings.json.bak-*"))
    assert len(backups) == 3
    assert json.loads(backups[0].read_text()) == {"statusLine": {"command": "first"}}


def test_uninstall_only_removes_ours(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"model": "opus", "statusLine": {"command": "other"}}))
    uninstall(p)
    assert read(p)["statusLine"] == {"command": "other"}

    install(p, force=True, exe=EXE)
    uninstall(p)
    assert read(p) == {"model": "opus"}


def test_buddy_sets_and_clears_refresh_interval(tmp_path):
    p = tmp_path / "settings.json"
    install(p, flags=["--buddy"], exe=EXE)
    assert read(p)["statusLine"]["refreshInterval"] == 1
    install(p, flags=["--pace"], exe=EXE)  # 버디 끄기
    assert "refreshInterval" not in read(p)["statusLine"]


def test_buddy_wrap_restore_removes_refresh(tmp_path):
    p = tmp_path / "settings.json"
    original = {"type": "command", "command": "my.sh"}
    p.write_text(json.dumps({"statusLine": original}))
    install(p, wrap=True, flags=["--buddy"], exe=EXE)
    assert read(p)["statusLine"]["refreshInterval"] == 1
    uninstall(p)
    assert read(p)["statusLine"] == original


def test_hooks_install_keeps_user_hooks_and_uninstall_strips_ours(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}))
    install(p, flags=["--buddy"], hooks=True, exe=EXE)
    hooks = read(p)["hooks"]
    assert set(hooks) == {"Notification", "PreToolUse", "UserPromptSubmit", "Stop", "PreCompact", "PostCompact"}
    cmds = [h["command"] for gs in hooks.values() for g in gs for h in g["hooks"]]
    assert "echo mine" in cmds
    assert sum(" hook " in c for c in cmds) == 7
    assert any(g.get("matcher") == "permission_prompt" for g in hooks["Notification"])

    install(p, flags=["--buddy"], hooks=True, exe=EXE)  # 두 번 해도 중복 안 됨
    cmds = [h["command"] for gs in read(p)["hooks"].values() for g in gs for h in g["hooks"]]
    assert sum(" hook " in c for c in cmds) == 7

    uninstall(p)
    assert read(p)["hooks"] == {"Stop": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}


def test_reinstall_without_hooks_removes_them(tmp_path):
    p = tmp_path / "settings.json"
    install(p, flags=["--buddy"], hooks=True, exe=EXE)
    install(p, flags=["--buddy"], exe=EXE)
    assert "hooks" not in read(p)


def test_uninstall_removes_state_file(tmp_path):
    p = tmp_path / "settings.json"
    install(p, exe=EXE)
    (tmp_path / "cc-usage-line-state.json").write_text("{}")
    uninstall(p)
    assert not (tmp_path / "cc-usage-line-state.json").exists()
