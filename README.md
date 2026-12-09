# cc-usage-line

[![PyPI](https://img.shields.io/pypi/v/cc-usage-line)](https://pypi.org/project/cc-usage-line/)
[![test](https://github.com/sinzzanggu/cc-usage-line/actions/workflows/test.yml/badge.svg)](https://github.com/sinzzanggu/cc-usage-line/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/sinzzanggu/cc-usage-line/blob/main/LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![No network](https://img.shields.io/badge/network-none-brightgreen)

**Claude Code 상태줄에 사는 잔소리 할아버지.** 5시간·주간 한도 게이지를 지팡이로 톡톡 치면서, 이 속도면 언제 바닥나는지 알려줍니다.

> A grumpy pixel grandpa who lives in your Claude Code status line, pokes your 5-hour and weekly usage gauges with his cane, and tells you when you're about to run dry. No network, no credentials.

![buddy](https://raw.githubusercontent.com/sinzzanggu/cc-usage-line/main/docs/buddy.gif)

## 바로 구경하기

설치하지 않고 터미널에서 바로 돌려볼 수 있습니다. 상태별 장면이 15초마다 바뀌고, Ctrl+C로 끝납니다.

```bash
uvx cc-usage-line demo --lang ko
```

## 설치

[uv](https://docs.astral.sh/uv/)가 필요합니다.

```bash
uv tool install cc-usage-line
cc-usage-line install --buddy --resets --lang ko --hooks   # 할아버지와 함께 (추천)
cc-usage-line install --resets --pace                      # 한 줄로 간단하게
```

<details>
<summary>GitHub 최신 코드로 설치하기</summary>

```bash
uv tool install git+https://github.com/sinzzanggu/cc-usage-line
```
</details>

이미 다른 상태줄을 쓰고 있다면 `--wrap`을 붙이세요. 기존 상태줄 출력 뒤에 사용량이 붙습니다.

```bash
cc-usage-line install --wrap --buddy --resets --lang ko --hooks
```

`install`이 하는 일:

- `~/.claude/settings.json`에 `statusLine` 항목만 추가합니다. 다른 키는 건드리지 않습니다.
- 수정 전에 `settings.json.bak-<시각>` 백업을 남깁니다.
- 실행 파일의 절대경로를 넣습니다. IDE처럼 `PATH`에 `~/.local/bin`이 없는 환경에서도 동작합니다.
- 다른 statusLine이 이미 있으면 멈추고 `--wrap` 또는 `--force` 중 하나를 고르게 합니다.
- JSON이 깨져 있으면 아무것도 쓰지 않습니다.
- 옵션을 바꾸고 싶으면 `install`을 다시 실행하면 됩니다. 감싸고 있던 명령은 유지됩니다.
- `--hooks`를 붙이면 Claude Code hook 항목을 추가합니다 (아래 "할아버지가 아는 것" 참고). 기존 hook은 건드리지 않고, `uninstall`하면 우리 것만 뺍니다.

`CLAUDE_CONFIG_DIR` 환경변수가 설정되어 있으면 그 경로를 사용합니다.

## 🧓 버디 모드

할아버지는 사용량을 쓰는 **속도**를 보고 기분이 바뀝니다. 5h와 7d 중 더 위험한 쪽 게이지를 골라 지팡이로 칩니다.

| 상태 | 할아버지 |
|---|---|
| 여유 (예상 80% 미만) | 산책하다 게이지를 툭 치고 "허허, 아직 넉넉하구먼" |
| 주의 (예상 80~110%) | 땀 흘리며 "이 속도면 리셋 땐 92%쯤이겠구먼", 100%를 살짝 넘으면 "아슬아슬하구먼… 리셋 2분 전에 바닥나겠어" |
| 위험 (예상 110% 이상) | 게이지 옆에서 지팡이를 휘두르며 "이 속도면 리셋보다 1시간 10분 먼저 바닥나!" |
| 소진 (99% 이상) | 게이지 옆에 주저앉아 꾸벅꾸벅, "다 썼구먼… 리셋은 42분 뒤" |
| 대기 (데이터 없음) | 드르렁… zzZ |
| 허락 대기 (`--hooks`) | 지팡이를 번쩍이며 "이놈아! 허락 기다리고 있잖아!" |
| 응답 끝남 (`--hooks`) | 서성이며 "다 끝났구먼, 뭐 하고 있나" |

### 🎣 기다리는 시간은 낚시 시간 (`--hooks`)

프롬프트를 보내면 할아버지가 낚싯대를 드리우고, Claude가 답하는 동안 찌를 봅니다. 응답이 끝나면 뭐가 잡혔는지 들어 보입니다.

- 오래 기다릴수록 큰 게 나옵니다. 몇 초 만에 끝난 답은 장화나 빈 깡통, 몇 분 걸린 답은 잉어·메기·가물치.
- 가끔 허탕도 치고, 드물게 금반지·엽전·거북이가 걸립니다. 용을 낚았다는 사람은 아직 없습니다.
- 잡은 건 도감에 남습니다: `cc-usage-line album`

```
🎣 목격 도감 — 5종 / 12마리
  ★★    잉어       ×3   처음 12/09  최장 4분 12초
  ★     붕어       ×6   처음 12/09  최장 1분 03초
  ·     헌 장화    ×2   처음 12/09  최장 0분 06초
  아직 못 본 것: 12종
```

**오른쪽 어항**: 터미널이 넓으면(100칸 이상) 게이지 오른쪽에 어항이 생기고, 도감에 있는 종류마다 한 마리씩 헤엄칩니다. 희귀할수록 크고 느리고, 장화·깡통·반지는 바닥에 가라앉아 있습니다. **새 종류를 잡으면 20초 동안 `★ 도감에 새 식구!`** 안내가 뜹니다. 전체 목록은 어항 바닥에 적힌 대로 Claude Code 안에서 `!cc-usage-line album` 으로 봅니다 (`!`를 붙이면 Claude에게 보내지 않고 셸에서 바로 실행돼 토큰을 쓰지 않습니다).

한도가 위험해도 낚시는 계속합니다. 대신 "리셋보다 40분 먼저 바닥나!" 같은 경고가 낚시 멘트 사이에 끼어듭니다. 소진(100%)과 허락 대기만 낚시를 멈춥니다. 따로 할 건 아무것도 없습니다. 평소처럼 Claude Code를 쓰면 됩니다.

### 할아버지가 아는 것

기분 멘트 사이사이에 잔소리가 끼어듭니다.

| 잔소리 | 언제 | 어디서 아나 |
|---|---|---|
| "대화가 길구먼, `/compact` 한번 하게" | 컨텍스트 80% 이상 (95%부터는 더 크게) | Claude Code가 상태줄에 넘겨주는 `context_window` |
| "두 시간째구먼, 물이라도 마시게" | 연속 작업 2시간 이상 (4시간부터는 밥 먹었냐고) | `--hooks`가 있으면 프롬프트 간격으로 잰 **실제 작업 시간** (30분 넘게 비면 쉰 걸로 보고 다시 셈). 없으면 세션을 연 뒤 흐른 시간 |
| "이놈아! 허락 기다리고 있잖아!" | 권한 프롬프트가 6초 넘게 떠 있을 때 | `--hooks`로 등록한 `Notification` hook |
| "다 끝났구먼, 뭐 하고 있나" | 응답이 끝나고 한참 가만히 있을 때 | 같은 hook의 `idle_prompt` |

4번째 줄에는 컨텍스트 미니 게이지 `ctx ▰▰▰▱▱▱ 48%`가 붙습니다.

### 바닥나는 시점은 어떻게 계산하나

- 기본은 창이 시작된 뒤 지금까지의 **평균 속도**(사용률 ÷ 지난 시간)입니다.
- 버디 모드는 상태줄이 그려질 때마다 사용률을 로컬 파일(`~/.claude/cc-usage-line-state.json`)에 기록하고, **최근 30분의 속도**가 모이면 그걸 우선 씁니다. 오전에 쉬다가 오후에 몰아 쓰는 경우를 잡기 위해서입니다.
- 파일에 저장되는 것은 시각·사용률 숫자, 세션 ID, 낚시 도감뿐이고, `uninstall`하면 지웁니다. 네트워크로 나가는 것은 없습니다.

- 바닥나는 시점은 **리셋보다 얼마나 먼저**인지로 말합니다. 예상치가 100%를 조금 넘는 정도(110% 미만)는 오차 범위로 보고 "위험"이 아닌 "주의"로 다룹니다.
- 버디 모드에서는 **막대 색도 할아버지와 같은 기준(쓰는 속도)**을 따릅니다. 30%만 썼어도 속도가 빠르면 노랗게 됩니다. 숫자는 실제 사용률 그대로입니다.
- 상태줄을 **4줄** 차지하고, **트루컬러**를 지원하는 터미널이 필요합니다 (Windows Terminal, iTerm2, 대부분의 최신 터미널).
- `install --buddy`는 `refreshInterval: 1`을 함께 넣어 매초 다시 그립니다. 실행 한 번에 수십 ms라 부담은 거의 없습니다.
- 터미널 폭이 50칸보다 좁거나 `--no-color`면 자동으로 한 줄 표시로 돌아갑니다.
- 멘트 언어는 `LANG` 환경변수로 자동 선택되고, `--lang ko|en`으로 고정할 수 있습니다.

> **멘트가 영어로 나오나요?** WSL·우분투 기본 설정은 `LANG`이 `C.UTF-8`이나 `en_US.UTF-8`이라 영어로 선택됩니다.
> 시스템 언어는 그대로 두고 버디 멘트만 한국어로 고정하려면:
>
> ```bash
> cc-usage-line install --buddy --resets --lang ko
> ```

## 🎭 캐릭터 팩

할아버지는 첫 번째 캐릭터일 뿐입니다. 캐릭터는 **폴더 하나**로 추가할 수 있고, 코드를 건드릴 필요가 없습니다.

```bash
cc-usage-line characters                 # 쓸 수 있는 캐릭터 목록
cc-usage-line demo --character grandpa   # 미리보기
cc-usage-line install --buddy --character grandpa
```

팩 구조 (`src/cc_usage_line/characters/<이름>/`):

```
character.json   이름, 팔레트, 장면(scenes), 멘트(lines)
stand.txt        스프라이트: 한 줄 = 픽셀 한 줄, 글자 = 팔레트 키, '.' = 투명
step.txt         걷기 프레임
poke_hi.txt      위쪽(5h) 게이지를 치는 프레임
poke_lo.txt      아래쪽(7d) 게이지를 치는 프레임
...              그 외 장면에서 쓰는 스프라이트는 자유
```

- 크기는 자유지만 높이는 짝수여야 합니다 (터미널 한 줄 = 픽셀 두 줄). 할아버지는 10×8입니다.
- `scenes`는 기분별 1초 단위 프레임 목록입니다. `"walk_in"`/`"walk_out"`은 걸어오고 걸어가는 매크로, `["sprite", "home"|"far", 친다?, 반전?]`은 한 프레임입니다.
- `lines`는 언어별 기분·잔소리 멘트입니다. `{gap}`, `{proj}`, `{reset}`, `{ctx}` 같은 값이 들어갈 수 있고, 값이 없는 멘트는 자동으로 건너뜁니다.
- 로더가 크기·팔레트·필수 스프라이트·장면을 검사해서 틀리면 어디가 틀렸는지 알려줍니다.

새 캐릭터 PR 환영합니다. `characters/grandpa/`를 복사해서 시작하면 됩니다.

## 한 줄 모드

할아버지 없이 숫자만 간단히 볼 수도 있습니다.

![demo](https://raw.githubusercontent.com/sinzzanggu/cc-usage-line/main/docs/demo.svg)

## 왜 만들었나

비슷한 도구 중에는 `~/.claude/.credentials.json`의 OAuth 토큰을 읽어 API를 직접 호출하거나, 토큰을 갱신해 파일에 다시 쓰는 것들이 있습니다.
cc-usage-line은 **Claude Code가 상태줄 스크립트에 stdin으로 넘겨주는 `rate_limits` 값만** 읽습니다.

- 네트워크 호출 없음
- 인증 파일 접근 없음
- 외부 의존성 없음 (표준 라이브러리만 사용)
- 추가 사용량이나 과금 없음

## 옵션

| 옵션 | 설명 |
|---|---|
| (없음) | `5h 30% │ 7d 22%` |
| `--resets` | 5h는 리셋까지 남은 시간 `(2h29m)`, 7d는 리셋 요일·시각 `(Fri 03:01)` |
| `--pace` | 지금 속도를 유지했을 때 창이 끝날 때의 예상 사용률. 🟢 80% 미만, 🟡 100% 미만, 🔴 한도 초과 예상 |
| `--buddy` | 도트 할아버지 모드 (위 참고) |
| `--lang ko\|en` | 버디 멘트 언어 |
| `--character NAME` | 버디 캐릭터 (기본 `grandpa`) |
| `install --hooks` | 낚시·권한 대기·응답 완료를 알 수 있게 Claude Code hook 등록 |
| `album` | 낚시 도감 |
| `--wrap CMD` | `CMD`를 같은 입력으로 실행하고, 그 출력 뒤에 사용량을 붙임 |
| `--no-color` | 색상 끄기 |

사용률 숫자의 색은 절대값 기준입니다: 50% 미만 초록, 80% 미만 노랑, 그 이상 빨강.
`--pace`는 창이 5% 이상 지난 뒤부터 표시됩니다. 막 시작한 창은 예측이 너무 흔들리기 때문입니다.

## 제거

```bash
cc-usage-line uninstall      # 감쌌던 경우 원래 상태줄로 복원, 아니면 statusLine 제거
uv tool uninstall cc-usage-line
```

## 참고

- 사용률은 **Pro/Max 구독 계정**에서만 제공되고, **세션의 첫 응답 이후**에 채워집니다. 그 전에는 `5h -- │ 7d --`로 표시됩니다.
- 일부 Claude Code 버전에서 `rate_limits`가 빠졌다는 보고가 있습니다. 계속 `--`만 보이면 `claude update`로 업데이트해 보세요.
- `--wrap`으로 감싼 명령이 3초 안에 끝나지 않으면 그 출력은 생략하고 사용량만 표시합니다.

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

버디 미리보기 GIF는 실제 상태줄과 같은 화면 데이터로 그립니다:

```bash
uv run --with pillow python tools/preview.py --font <한글 폰트 경로> --width 100 -o docs/buddy.gif
```

## 배포 (메인테이너용)

`v*` 태그를 푸시하면 GitHub Actions가 테스트 후 PyPI에 배포합니다. 토큰 대신 [Trusted Publishing](https://docs.pypi.org/trusted-publishers/)을 씁니다.

1. PyPI → Publishing → *Add a new pending publisher*: 프로젝트 `cc-usage-line`, 저장소 `sinzzanggu/cc-usage-line`, 워크플로 `publish.yml`, 환경 `pypi`
2. GitHub 저장소 Settings → Environments → `pypi` 생성
3. `pyproject.toml`과 `__init__.py`의 버전을 올리고 커밋 → `git tag v0.6.0 && git push origin v0.6.0`

## License

MIT
