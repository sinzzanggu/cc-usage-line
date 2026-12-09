from __future__ import annotations

import argparse
import json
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
    p.add_argument("--character", metavar="NAME", help="버디 캐릭터 (기본: grandpa). `cc-usage-line characters` 로 목록")
    p.add_argument("--dump", action="store_true",
                   help="Claude Code가 넘겨준 입력을 ~/.claude/cc-usage-line-input.json 에 저장 (디버깅용)")


def display_flags(args: argparse.Namespace) -> list[str]:
    flags = [f for f, on in (
        ("--resets", args.resets), ("--pace", args.pace),
        ("--no-color", args.no_color), ("--buddy", args.buddy),
    ) if on]
    if args.lang:
        flags += ["--lang", args.lang]
    if args.character:
        flags += ["--character", args.character]
    if args.dump:
        flags += ["--dump"]
    return flags


def dump_input(raw: str) -> None:
    """상태줄 입력을 그대로 파일에 남긴다. 로컬에만 쓰고, 실패해도 상태줄은 계속 그린다."""
    from .state import state_path
    p = state_path().with_name("cc-usage-line-input.json")
    try:
        try:
            pretty = json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
        except ValueError:
            pretty = raw
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(pretty, encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass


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
    p_install.add_argument("--hooks", action="store_true",
                           help="Claude Code hook 등록: 권한 허락을 기다리거나 응답이 끝나면 할아버지가 알려줌")
    sub.add_parser("uninstall", help="statusLine 등록 해제 (감쌌던 경우 원래대로 복원)")
    p_demo = sub.add_parser("demo", help="터미널에서 버디 애니메이션 미리보기 (Ctrl+C로 종료)")
    p_demo.add_argument("--lang", choices=("ko", "en"))
    p_demo.add_argument("--character", metavar="NAME")
    sub.add_parser("characters", help="쓸 수 있는 캐릭터 목록")
    p_album = sub.add_parser("album", help="낚시 도감: 지금까지 잡은 것")
    p_album.add_argument("--lang", choices=("ko", "en"))
    p_demo.add_argument("--seconds", type=int, default=0, help="이 시간 뒤 자동 종료 (0 = 계속)")
    p_hook = sub.add_parser("hook", help="(Claude Code hook이 호출) 세션 상태 기록")
    p_hook.add_argument("action", choices=("waiting", "idle", "clear", "prompt", "stop", "compact_start", "compact_end"))

    args = parser.parse_args(argv)

    if getattr(args, "character", None) and args.cmd in ("install", "demo"):
        from . import characters
        if args.character not in characters.available():
            print(f"오류: 캐릭터 '{args.character}' 이(가) 없습니다. 있는 것: {', '.join(characters.available())}",
                  file=sys.stderr)
            return 1

    if args.cmd == "install":
        return _run(lambda: install(flags=display_flags(args), force=args.force, wrap=args.wrap, hooks=args.hooks))
    if args.cmd == "hook":
        return hook(args.action, sys.stdin.read() if not sys.stdin.isatty() else "")
    if args.cmd == "uninstall":
        return _run(uninstall)
    if args.cmd == "demo":
        return demo(args.lang or detect_lang(), args.seconds, args.character)
    if args.cmd == "characters":
        return list_characters(args.lang or detect_lang())
    if args.cmd == "album":
        from . import fishing as F
        from . import state as S
        print("\n".join(F.album_lines(S.load(), args.lang or detect_lang())))
        return 0

    if sys.stdin.isatty():
        parser.print_help()
        return 0

    raw = sys.stdin.read()
    if args.dump:
        dump_input(raw)
    ours = render(
        raw, use_color=not args.no_color, resets=args.resets, pace=args.pace,
        buddy=args.buddy, width=term_width(), lang=args.lang or detect_lang(),
        character=args.character,
    )
    if args.wrap:
        ours = combine(run_wrapped(args.wrap, raw), ours)
    print(ours)
    return 0


def hook(action: str, raw: str) -> int:
    """Claude Code hook에서 호출된다. 세션 ID별로 '대기 중' 표시를 켜고 끈다. 항상 0으로 끝난다."""
    import time

    from . import fishing as F
    from . import state as S

    try:
        sid = S.read_session_id(raw)
        if sid:
            st = S.load()
            now = time.time()
            if action == "clear":
                S.clear_flags(st, sid)
            elif action == "prompt":   # 사용자가 프롬프트를 보냄: 대기 해제 + 작업 시간 기록 + 낚시 시작
                S.clear_flags(st, sid)
                S.touch_activity(st, sid, now)
                F.start(st, sid, now)
            elif action == "stop":     # 응답 끝: 대기 해제 + 낚시 결과
                S.clear_flags(st, sid)
                F.finish(st, sid, now)
                S.compact_end(st, sid, now)
            elif action == "compact_start":
                S.compact_start(st, sid, now)
            elif action == "compact_end":
                S.compact_end(st, sid, now)
            else:
                S.set_flag(st, sid, action, now)
            S.save(st)
    except Exception:
        pass  # hook 실패가 Claude Code를 막으면 안 된다
    return 0


DEMO_SCENES = (  # (5h 사용률, 5h 창 경과 비율, 7d 사용률, ctx%, 세션 시간(초), hook 상태) — 장면마다 15초
    (30, 0.60, 20, 35, 1200, None),      # 여유
    (45, 0.50, 30, 84, 1200, None),      # 주의 + 컨텍스트 잔소리
    (39.5, 0.39, 25, 50, 2.5 * 3600, None),  # 아슬아슬 + 휴식 잔소리
    (60, 0.30, 40, 97, 1200, None),      # 위험 + 컨텍스트 꽉 참
    (30, 0.60, 20, 35, 1200, "fishing"), # 응답 기다리는 동안 낚시
    (30, 0.60, 20, 35, 1200, "catch"),   # 잡았다!
    (30, 0.60, 20, 91, 1200, "compacting"),  # 컨텍스트 압축 중
    (30, 0.60, 20, 14, 1200, "compacted"),   # 압축 끝
    (30, 0.60, 20, 35, 1200, "waiting"), # 권한 허락 기다리는 중
    (30, 0.60, 20, 35, 1200, "idle"),    # 응답 끝나고 기다리는 중
    (100, 0.85, 63, 20, 1200, None),     # 소진
    (None, 0, None, None, 0, None),      # 대기
)


def list_characters(lang: str) -> int:
    from . import characters
    for name in characters.available():
        c = characters.load(name)
        display = c.display.get(lang) or c.display.get("en") or name
        by = f"  by {c.author}" if c.author else ""
        print(f"{name:<12} {display}{by}" + ("   (기본)" if name == characters.DEFAULT else ""))
    return 0


def demo(lang: str, seconds: int = 0, character: Optional[str] = None) -> int:
    """가짜 사용량으로 상태별 장면을 돌려가며, Claude Code처럼 매초 다시 그린다."""
    import json
    import time

    start, drawn = time.time(), 0
    try:
        while True:
            now = time.time()
            if seconds and now - start >= seconds:
                return 0
            five, frac, seven, ctx, dur, flag = DEMO_SCENES[int((now - start) // 15) % len(DEMO_SCENES)]
            rl, payload = {}, {"session_id": "demo"}
            if five is not None:
                rl["five_hour"] = {"used_percentage": five, "resets_at": now + (1 - frac) * 5 * 3600}
                rl["seven_day"] = {"used_percentage": seven, "resets_at": now + 3 * 86400}
                payload["context_window"] = {"used_percentage": ctx}
                payload["cost"] = {"total_duration_ms": dur * 1000}
            payload["rate_limits"] = rl
            if flag == "fishing":
                st = {"sessions": {"demo": {"fishing_since": now - 30}}}
            elif flag == "catch":
                st = {"sessions": {"demo": {"last_catch": {"item": "carp", "sec": 95, "at": now}}}}
            elif flag == "compacting":
                st = {"sessions": {"demo": {"compacting": now, "compact_from": 91}}}
            elif flag == "compacted":
                st = {"sessions": {"demo": {"compacted": {"at": now, "from": 91}}}}
            else:
                st = {"sessions": {"demo": {flag: now}}} if flag else {}
            # 오른쪽 어항용 가짜 도감 (잡은 직후 장면에선 NEW 안내가 뜬다)
            st["album"] = {
                "crucian": {"n": 4, "first": now - 9000, "best_sec": 60},
                "loach": {"n": 2, "first": now - 8000, "best_sec": 40},
                "boot": {"n": 1, "first": now - 7000, "best_sec": 4},
                "mandarin": {"n": 1, "first": now - 6000, "best_sec": 700},
                "carp": {"n": 1, "first": now if flag == "catch" else now - 5000, "best_sec": 95},
            }
            out = render(json.dumps(payload), resets=True, buddy=True,
                         width=max(term_width_real(), 50), lang=lang, now=now,
                         use_state=False, demo_state=st, character=character)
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
