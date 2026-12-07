from __future__ import annotations

import argparse
import os
import subprocess
import sys
from typing import Optional

from . import __version__
from .render import render
from .settings import SettingsError, install, uninstall

WRAP_TIMEOUT = 3  # 감싼 명령이 멈춰도 상태줄 전체가 멈추지 않게


def add_display_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--resets", action="store_true", help="리셋까지 남은 시간(5h)과 리셋 요일·시각(7d) 표시")
    p.add_argument("--pace", action="store_true", help="현재 속도로 예상한 최종 사용률을 🟢🟡🔴로 표시")
    p.add_argument("--no-color", action="store_true", help="ANSI 색상 끄기")
    p.add_argument("--buddy", action="store_true", help="게이지를 지팡이로 톡톡 치며 한마디하는 도트 할아버지 (4줄, 트루컬러)")
    p.add_argument("--lang", choices=("ko", "en"), help="버디 멘트 언어 (기본: LANG 환경변수로 자동)")


def display_flags(args: argparse.Namespace) -> list[str]:
    flags = [f for f, on in (
        ("--resets", args.resets), ("--pace", args.pace),
        ("--no-color", args.no_color), ("--buddy", args.buddy),
    ) if on]
    if args.lang:
        flags += ["--lang", args.lang]
    return flags


def detect_lang() -> str:
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = os.environ.get(var, "")
        if v:
            return "ko" if v.lower().startswith("ko") else "en"
    return "en"


def term_width() -> int:
    """Claude Code가 COLUMNS 환경변수로 터미널 폭을 넘겨준다."""
    try:
        return int(os.environ.get("COLUMNS", ""))
    except ValueError:
        return 80


def run_wrapped(command: str, raw: str) -> str:
    """사용자의 기존 상태줄 명령을 같은 stdin으로 실행해 출력을 받는다. 실패하면 빈 문자열."""
    try:
        r = subprocess.run(
            command, shell=True, input=raw, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=WRAP_TIMEOUT,
        )
        return r.stdout.rstrip("\n")
    except (subprocess.SubprocessError, OSError):
        return ""


def combine(wrapped_out: str, ours: str) -> str:
    """기존 상태줄 출력의 마지막 줄 뒤에 붙인다 (여러 줄 상태줄도 유지).
    우리 출력이 여러 줄(버디)이면 기존 출력 아래에 둔다."""
    if not wrapped_out.strip():
        return ours
    if "\n" in ours:
        return f"{wrapped_out}\n{ours}"
    lines = wrapped_out.split("\n")
    lines[-1] = f"{lines[-1]} │ {ours}"
    return "\n".join(lines)


def _force_utf8() -> None:
    """Windows 콘솔 기본 인코딩(cp949 등)에서 │, 🟢 출력이 깨지지 않게."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: Optional[list[str]] = None) -> int:
    _force_utf8()
    parser = argparse.ArgumentParser(
        prog="cc-usage-line",
        description="Claude Code 상태줄에 5시간/주간 한도 사용률을 표시합니다. "
        "인자 없이 실행하면 stdin의 JSON을 읽어 한 줄을 출력합니다.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    add_display_flags(parser)
    parser.add_argument("--wrap", metavar="COMMAND", help="기존 상태줄 명령을 실행하고 그 뒤에 사용량을 붙임")

    sub = parser.add_subparsers(dest="cmd")
    p_install = sub.add_parser("install", help="~/.claude/settings.json 에 statusLine 등록")
    add_display_flags(p_install)
    g = p_install.add_mutually_exclusive_group()
    g.add_argument("--wrap", action="store_true", help="기존 statusLine이 있으면 감싸서 같이 표시")
    g.add_argument("--force", action="store_true", help="기존 statusLine 덮어쓰기")
    sub.add_parser("uninstall", help="statusLine 등록 해제 (감쌌던 경우 원래대로 복원)")
    p_demo = sub.add_parser("demo", help="터미널에서 버디 애니메이션 미리보기 (Ctrl+C로 종료)")
    p_demo.add_argument("--lang", choices=("ko", "en"))
    p_demo.add_argument("--seconds", type=int, default=0, help="이 시간 뒤 자동 종료 (0 = 계속)")

    args = parser.parse_args(argv)

    if args.cmd == "install":
        return _run(lambda: install(flags=display_flags(args), force=args.force, wrap=args.wrap))
    if args.cmd == "uninstall":
        return _run(uninstall)
    if args.cmd == "demo":
        return demo(args.lang or detect_lang(), args.seconds)

    if sys.stdin.isatty():
        parser.print_help()
        return 0

    raw = sys.stdin.read()
    ours = render(
        raw, use_color=not args.no_color, resets=args.resets, pace=args.pace,
        buddy=args.buddy, width=term_width(), lang=args.lang or detect_lang(),
    )
    if args.wrap:
        ours = combine(run_wrapped(args.wrap, raw), ours)
    print(ours)
    return 0


DEMO_SCENES = (  # (5h 사용률, 5h 창에서 지난 시간 비율, 7d 사용률) — 장면마다 15초
    (30, 0.60, 20),   # 여유
    (45, 0.50, 30),   # 주의
    (39.5, 0.39, 25), # 아슬아슬
    (60, 0.30, 40),   # 위험
    (100, 0.85, 63),  # 소진
    (None, 0, None),  # 대기
)


def demo(lang: str, seconds: int = 0) -> int:
    """가짜 사용량으로 상태별 장면을 돌려가며, Claude Code처럼 매초 다시 그린다."""
    import json
    import time

    start, drawn = time.time(), 0
    try:
        while True:
            now = time.time()
            if seconds and now - start >= seconds:
                return 0
            five, frac, seven = DEMO_SCENES[int((now - start) // 15) % len(DEMO_SCENES)]
            rl = {}
            if five is not None:
                rl["five_hour"] = {"used_percentage": five, "resets_at": now + (1 - frac) * 5 * 3600}
                rl["seven_day"] = {"used_percentage": seven, "resets_at": now + 3 * 86400}
            out = render(json.dumps({"rate_limits": rl}), resets=True, buddy=True,
                         width=max(term_width_real(), 50), lang=lang, now=now)
            lines = out.split("\n")
            # 이전 프레임 위로 커서를 올려 제자리에 다시 그린다
            sys.stdout.write("\033[%dA" % drawn if drawn else "")
            sys.stdout.write("".join("\r\033[2K" + l + "\n" for l in lines))
            sys.stdout.flush()
            drawn = len(lines)
            time.sleep(1 - (time.time() % 1))
    except KeyboardInterrupt:
        return 0


def term_width_real() -> int:
    import shutil
    return shutil.get_terminal_size((80, 24)).columns


def _run(fn) -> int:
    try:
        print(fn())
        return 0
    except SettingsError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
