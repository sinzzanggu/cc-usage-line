import json
import sys

from cc_usage_line.cli import combine, run_wrapped

RAW = json.dumps({"rate_limits": {"five_hour": {"used_percentage": 30}}})


def test_combine():
    assert combine("", "5h 30%") == "5h 30%"
    assert combine("main · opus", "5h 30%") == "main · opus │ 5h 30%"
    assert combine("line1\nline2", "5h 30%") == "line1\nline2 │ 5h 30%"


def test_run_wrapped_passes_stdin():
    py = f'"{sys.executable}"'
    out = run_wrapped(f'{py} -c "import sys,json; print(json.load(sys.stdin)[\'rate_limits\'] and \'ok\')"', RAW)
    assert out == "ok"


def test_run_wrapped_failure_is_silent():
    assert run_wrapped("definitely-not-a-real-command-xyz 2>/dev/null", RAW) == ""


def test_hook_subcommand_sets_and_clears_flag(tmp_path, monkeypatch):
    from cc_usage_line import state as S
    from cc_usage_line.cli import hook
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    assert hook("waiting", '{"session_id": "s1"}') == 0
    assert S.get_flag(S.load(), "s1", __import__("time").time()) == "waiting"
    assert hook("clear", '{"session_id": "s1"}') == 0
    assert S.get_flag(S.load(), "s1", __import__("time").time()) is None
    assert hook("waiting", "garbage") == 0  # 절대 실패하지 않는다


def test_hook_prompt_records_activity_and_clears_waiting(tmp_path, monkeypatch):
    import time
    from cc_usage_line import state as S
    from cc_usage_line.cli import hook
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    hook("waiting", '{"session_id": "s1"}')
    assert hook("prompt", '{"session_id": "s1"}') == 0
    st = S.load()
    assert S.get_flag(st, "s1", time.time()) is None
    assert S.work_duration(st, "s1", time.time()) is not None


def test_hook_prompt_then_stop_fishes(tmp_path, monkeypatch):
    import json
    from cc_usage_line import state as S
    from cc_usage_line.cli import hook
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    hook("prompt", '{"session_id": "s1"}')
    st = S.load()
    assert "fishing_since" in st["sessions"]["s1"]
    st["sessions"]["s1"]["fishing_since"] -= 100  # 100초 기다린 셈
    S.save(st)
    hook("stop", '{"session_id": "s1"}')
    st = S.load()
    assert "fishing_since" not in st["sessions"]["s1"]
    assert st["sessions"]["s1"]["last_catch"]["sec"] >= 100


def test_dump_writes_input_and_still_renders(tmp_path, monkeypatch, capsys):
    import io
    import json as _json
    from cc_usage_line.cli import main
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    raw = '{"rate_limits": {"five_hour": {"used_percentage": 30}}, "extra": {"x": 1}}'
    monkeypatch.setattr("sys.stdin", io.StringIO(raw))
    assert main(["--dump", "--no-color"]) == 0
    assert "5h 30%" in capsys.readouterr().out
    saved = _json.loads((tmp_path / "cc-usage-line-input.json").read_text(encoding="utf-8"))
    assert saved["extra"] == {"x": 1}


def test_dump_is_kept_by_install(tmp_path):
    import json as _json
    from cc_usage_line.settings import install
    p = tmp_path / "settings.json"
    install(p, flags=["--buddy", "--dump"], exe="/x/cc-usage-line")
    assert "--dump" in _json.loads(p.read_text())["statusLine"]["command"]
