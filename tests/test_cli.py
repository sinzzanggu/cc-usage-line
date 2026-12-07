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
