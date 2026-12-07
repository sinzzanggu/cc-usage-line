from __future__ import annotations

import argparse
import sys

from . import __version__
from .render import render
from .settings import SettingsError, install, uninstall


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="cc-usage-line",
        description="Claude Code 상태줄에 5시간/주간 한도 사용률을 표시합니다. "
        "인자 없이 실행하면 stdin의 JSON을 읽어 한 줄을 출력합니다.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--no-color", action="store_true", help="ANSI 색상 끄기")
    sub = parser.add_subparsers(dest="cmd")
    p_install = sub.add_parser("install", help="~/.claude/settings.json 에 statusLine 등록")
    p_install.add_argument("--force", action="store_true", help="기존 statusLine 덮어쓰기")
    sub.add_parser("uninstall", help="statusLine 등록 해제")
    args = parser.parse_args(argv)

    if args.cmd == "install":
        return _run(lambda: install(force=args.force))
    if args.cmd == "uninstall":
        return _run(uninstall)

    if sys.stdin.isatty():
        parser.print_help()
        return 0
    print(render(sys.stdin.read(), use_color=not args.no_color))
    return 0


def _run(fn) -> int:
    try:
        print(fn())
        return 0
    except SettingsError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
