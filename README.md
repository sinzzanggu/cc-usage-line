# cc-usage-line

Claude Code 하단 상태줄에 **5시간 한도**와 **주간 한도** 사용률을 표시합니다.

```
5h 34% │ 7d 15%
```

색으로 상태를 알려줍니다. 50% 미만은 🟢 초록, 80% 미만은 🟡 노랑, 그 이상은 🔴 빨강입니다.

> Shows Claude Code's 5-hour and weekly plan usage in the status line. No network calls, no credential access.

## 왜 만들었나

비슷한 도구 중에는 `~/.claude/.credentials.json`의 OAuth 토큰을 읽어 API를 직접 호출하거나, 토큰을 갱신해 파일에 다시 쓰는 것들이 있습니다.
cc-usage-line은 **Claude Code가 상태줄 스크립트에 stdin으로 넘겨주는 `rate_limits` 값만** 읽습니다.

- 네트워크 호출 없음
- 인증 파일 접근 없음
- 외부 의존성 없음 (표준 라이브러리만 사용)
- 추가 사용량이나 과금 없음

## 설치

[uv](https://docs.astral.sh/uv/)가 필요합니다.

```bash
uv tool install git+https://github.com/sinzzanggu/cc-usage-line
cc-usage-line install
```

`install`은 `~/.claude/settings.json`에 `statusLine` 항목만 추가합니다.

- 기존 설정의 다른 키는 건드리지 않습니다.
- 수정 전에 `settings.json.bak-<시각>` 백업을 남깁니다.
- 이미 다른 statusLine이 설정되어 있으면 덮어쓰지 않고 멈춥니다. 덮어쓰려면 `--force`를 붙이세요.
- JSON이 깨져 있으면 아무것도 쓰지 않습니다.

`CLAUDE_CONFIG_DIR` 환경변수가 설정되어 있으면 그 경로를 사용합니다.

### 수동 설정

`~/.claude/settings.json`:

```json
{
  "statusLine": { "type": "command", "command": "cc-usage-line", "padding": 0 }
}
```

## 제거

```bash
cc-usage-line uninstall      # settings.json에서 statusLine 제거 (cc-usage-line 것일 때만)
uv tool uninstall cc-usage-line
```

## 참고

- 사용률은 **Pro/Max 구독 계정**에서만 제공되고, **세션의 첫 응답 이후**에 채워집니다. 그 전에는 `5h -- │ 7d --`로 표시됩니다.
- 한쪽 창만 값이 있으면 다른 쪽은 `--`로 표시됩니다.
- 일부 Claude Code 버전에서 `rate_limits`가 빠졌다는 보고가 있습니다. 계속 `--`만 보이면 `claude update`로 업데이트해 보세요.
- 색을 끄려면 command를 `cc-usage-line --no-color`로 바꾸세요.

## 직접 테스트

```bash
echo '{"rate_limits":{"five_hour":{"used_percentage":34},"seven_day":{"used_percentage":15}}}' | cc-usage-line
```

## 개발

```bash
git clone https://github.com/sinzzanggu/cc-usage-line
cd cc-usage-line
uv run --with pytest pytest -q
```

## License

MIT
