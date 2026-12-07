import json

import pytest

from cc_usage_line.settings import COMMAND, SettingsError, install, uninstall


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def test_install_creates_file(tmp_path):
    p = tmp_path / ".claude" / "settings.json"
    install(p)
    assert read(p)["statusLine"]["command"] == COMMAND


def test_install_keeps_other_keys_and_backs_up(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"model": "opus", "permissions": {"allow": ["Bash(ls)"]}}))
    install(p)
    data = read(p)
    assert data["model"] == "opus"
    assert data["permissions"] == {"allow": ["Bash(ls)"]}
    assert data["statusLine"]["command"] == COMMAND
    assert len(list(tmp_path.glob("settings.json.bak-*"))) == 1


def test_install_refuses_to_overwrite_other_statusline(tmp_path):
    p = tmp_path / "settings.json"
    original = {"statusLine": {"type": "command", "command": "my-script.sh"}}
    p.write_text(json.dumps(original))
    with pytest.raises(SettingsError):
        install(p)
    assert read(p) == original
    install(p, force=True)
    assert read(p)["statusLine"]["command"] == COMMAND


def test_install_refuses_broken_json(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text("{ broken")
    with pytest.raises(SettingsError):
        install(p)
    assert p.read_text() == "{ broken"


def test_install_is_idempotent(tmp_path):
    p = tmp_path / "settings.json"
    install(p)
    assert "이미" in install(p)


def test_uninstall_only_removes_ours(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"model": "opus", "statusLine": {"command": "other"}}))
    uninstall(p)
    assert read(p)["statusLine"] == {"command": "other"}

    install(p, force=True)
    uninstall(p)
    assert read(p) == {"model": "opus"}
