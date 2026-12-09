# cc-usage-line

[![test](https://github.com/sinzzanggu/cc-usage-line/actions/workflows/test.yml/badge.svg)](https://github.com/sinzzanggu/cc-usage-line/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/sinzzanggu/cc-usage-line/blob/main/LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![No network](https://img.shields.io/badge/network-none-brightgreen)

**Claude Code 상태줄에 사는 잔소리 할아버지.**
5시간·주간 한도 게이지를 지팡이로 톡톡 치면서 이 속도면 언제 바닥나는지 알려주고, Claude가 답하는 동안엔 낚시를 합니다.

> A grumpy pixel grandpa who lives in your Claude Code status line. He pokes your 5-hour and weekly usage gauges, tells you when you're about to run dry, and goes fishing while Claude thinks. No network, no credentials.

![buddy](https://raw.githubusercontent.com/sinzzanggu/cc-usage-line/main/docs/buddy.gif)

## 바로 구경하기

설치 없이 터미널에서 돌려볼 수 있습니다. 상태별 장면이 15초마다 바뀌고, Ctrl+C로 끝납니다. ([uv](https://docs.astral.sh/uv/) 필요)

```bash
uvx --from git+https://github.com/sinzzanggu/cc-usage-line cc-usage-line demo --lang ko
```

## 설치

```bash
uv tool install git+https://github.com/sinzzanggu/cc-usage-line
cc-usage-line install --buddy --resets --lang ko --hooks
```

설치한 뒤 **Claude Code를 한 번 재시작**하세요. 상태줄은 바로 바뀌지만, 낚시·알림에 쓰는 hook은 Claude Code가 시작할 때 읽습니다.

할아버지 없이 숫자만 보고 싶다면:

```bash
cc-usage-line install --resets --pace
```

![one-line](https://raw.githubusercontent.com/sinzzanggu/cc-usage-line/main/docs/demo.svg)

## 할아버지가 하는 일

### 사용량을 보고 기분이 바뀝니다

지금까지 쓴 양이 아니라 **쓰는 속도**를 봅니다. 5h와 7d 중 더 위험한 쪽 게이지를 골라 지팡이로 칩니다.

| 상태 | 할아버지 |
|---|---|
| 여유 (리셋 때 예상 80% 미만) | 산책하다 게이지를 툭 치고 "허허, 아직 넉넉하구먼" |
| 주의 (예상 80~110%) | 땀 흘리며 "이 속도면 리셋 땐 92%쯤이겠구먼" / "아슬아슬하구먼… 리셋 2분 전에 바닥나겠어" |
| 위험 (예상 110% 이상) | 지팡이를 휘두르며 "이 속도면 리셋보다 1시간 10분 먼저 바닥나!" |
| 소진 (99% 이상) | 주저앉아 꾸벅꾸벅, "다 썼구먼… 리셋은 42분 뒤" |
| 데이터 없음 | 드르렁… zzZ |

막대 색도 같은 기준을 따릅니다. 30%만 썼어도 속도가 빠르면 노랗게 됩니다. 숫자는 실제 사용률 그대로입니다.

### 🎣 기다리는 시간엔 낚시를 합니다

프롬프트를 보내면 낚싯대를 드리우고, Claude가 답하는 동안 찌를 봅니다. 응답이 끝나면 뭐가 잡혔는지 들어 보입니다. **따로 할 건 없습니다.** 평소처럼 Claude Code를 쓰면 됩니다.

- 오래 기다릴수록 큰 게 나옵니다. 몇 초 만에 끝난 답은 장화나 깡통, 몇 분 걸린 답은 잉어·메기·가물치.
- 가끔 허탕도 치고, 드물게 금반지·엽전·거북이가 걸립니다. 용을 낚았다는 사람은 아직 없습니다.
- 한도가 위험해도 낚시는 계속하고, 경고는 낚시 멘트 사이에 끼어듭니다.

**어항과 도감**: 터미널 폭이 100칸 이상이면 게이지 오른쪽에 어항이 생기고, 지금까지 잡은 종류마다 한 마리씩 헤엄칩니다. 새 종류를 잡으면 20초 동안 `★ 도감에 새 식구!`가 뜹니다. 전체 목록은 Claude Code 안에서 `!cc-usage-line album`으로 봅니다. 앞에 `!`를 붙이면 Claude에게 보내지 않고 셸에서 바로 실행돼 토큰을 쓰지 않습니다.

```
🎣 목격 도감 — 5종 / 12마리
  ★★    잉어       ×3   처음 12/09  최장 4분 12초
  ★     붕어       ×6   처음 12/09  최장 1분 03초
  ·     헌 장화    ×2   처음 12/09  최장 0분 06초
  아직 못 본 것: 12종
```

### 🗜️ 컨텍스트를 압축할 때는 두루마리를 접습니다

Claude Code가 컨텍스트를 압축하면(자동이든 `/compact`든) 할아버지가 두루마리를 꾹꾹 눌러 접습니다. 끝나면 "88%가 12%로 줄었구먼, 개운하다" 하고 알려줍니다.

압축 자체는 Claude Code가 알아서 합니다. 할아버지는 그 순간을 눈에 보이게 해 줄 뿐입니다. hook으로는 압축을 시작시킬 수 없고, Claude Code의 자동 압축은 90%보다 이른 시점에 이미 일어납니다.

### 잔소리도 합니다

| 잔소리 | 언제 |
|---|---|
| "이놈아! 허락 기다리고 있잖아!" | 권한 확인 창이 떠 있는데 안 보고 있을 때 |
| "다 끝났구먼, 뭐 하고 있나" | 응답이 끝나고 한참 가만히 있을 때 |
| "대화가 길구먼, `/compact` 한번 하게" | 컨텍스트 80% 이상 (아래 `ctx` 미니 게이지) |
| "두 시간째구먼, 물이라도 마시게" | 쉬지 않고 2시간 이상 (4시간부터는 밥 먹었냐고) |

작업 시간은 프롬프트 사이 간격으로 잽니다. 30분 넘게 비면 쉰 걸로 보고 다시 셉니다.

## 안전한가요?

비슷한 도구 중에는 `~/.claude/.credentials.json`의 OAuth 토큰을 읽어 API를 직접 부르거나, 토큰을 갱신해 다시 쓰는 것들이 있습니다. cc-usage-line은 그러지 않습니다.

- **네트워크 호출 없음.** Claude Code가 상태줄에 넘겨주는 값(`rate_limits`, `context_window` 등)만 읽습니다.
- **인증 파일 접근 없음, 추가 과금 없음.**
- **외부 의존성 없음.** 표준 라이브러리만 씁니다.
- 로컬에 남기는 것은 `~/.claude/cc-usage-line-state.json` 하나입니다: 시각·사용률 숫자, 세션 ID, 낚시 도감. `uninstall`하면 지웁니다.

`install`은 `~/.claude/settings.json`을 이렇게 다룹니다.

- 고치기 전에 `settings.json.bak-<시각>` 백업을 남깁니다.
- 우리 항목(`statusLine`, `--hooks`의 hook)만 추가합니다. 다른 설정과 기존 hook은 건드리지 않습니다.
- 다른 상태줄이 이미 있으면 멈추고 `--wrap`(같이 쓰기) 또는 `--force`(덮어쓰기)를 고르게 합니다.
- JSON이 깨져 있으면 아무것도 쓰지 않습니다.

## 명령어

| 명령 | 설명 |
|---|---|
| `cc-usage-line install [옵션]` | 상태줄 등록. 옵션을 바꾸려면 다시 실행 |
| `cc-usage-line uninstall` | 등록 해제. `--wrap`으로 감쌌다면 원래 상태줄로 복원 |
| `cc-usage-line demo` | 가짜 데이터로 장면 미리보기 |
| `cc-usage-line album` | 낚시 도감 |
| `cc-usage-line characters` | 쓸 수 있는 캐릭터 목록 |

`install` 옵션:

| 옵션 | 설명 |
|---|---|
| `--buddy` | 할아버지 모드 (4줄, 매초 다시 그림) |
| `--hooks` | 낚시·압축·허락 대기·작업 시간을 위한 Claude Code hook 등록 |
| `--lang ko\|en` | 멘트 언어. 생략하면 `LANG` 환경변수로 자동 |
| `--resets` | 리셋까지 남은 시간(5h)과 리셋 요일·시각(7d) |
| `--pace` | 한 줄 모드에서 속도 예측을 🟢🟡🔴로 |
| `--character NAME` | 캐릭터 선택 (기본 `grandpa`) |
| `--wrap` | 이미 쓰던 상태줄과 같이 쓰기 (원래 출력 뒤에 붙음) |
| `--force` | 이미 쓰던 상태줄 덮어쓰기 |
| `--no-color` | 색 끄기 (할아버지 모드는 꺼짐) |
| `--dump` | Claude Code가 넘겨준 입력을 `~/.claude/cc-usage-line-input.json`에 저장 (디버깅용) |

`CLAUDE_CONFIG_DIR` 환경변수가 있으면 그 경로의 설정을 씁니다.

## 문제 해결

**멘트가 영어로 나와요.** WSL·우분투 기본 `LANG`이 `C.UTF-8`이나 `en_US.UTF-8`이라서 그렇습니다. `--lang ko`를 붙여 다시 설치하세요.

**`5h -- │ 7d --`만 보여요.** 사용률은 Pro/Max 구독에서만 나오고, 세션의 첫 응답 이후에 채워집니다. 계속 그대로면 `claude update`로 Claude Code를 업데이트해 보세요.

**낚시를 안 해요.** `--hooks`로 설치했는지, 설치한 뒤 Claude Code를 재시작했는지 확인하세요. `~/.claude/cc-usage-line-state.json`에 `fishing_since`가 생기면 hook은 동작하는 것입니다.

**어항이 안 보여요.** 터미널 폭이 100칸 이상일 때만 그립니다. 50칸보다 좁으면 할아버지도 한 줄 표시로 바뀝니다.

**게이지는 남았는데 한도에 걸렸다고 나와요.** 모델별 한도(예: 특정 모델 전용 주간 한도)에 걸렸을 수 있습니다. 상태줄이 받는 값은 5시간·주간 전체 한도뿐이라 모델별 한도는 게이지에 안 보입니다. Claude Code에서 `/usage`로 확인하세요.

**상태줄이 실제로 뭘 받는지 보고 싶어요.** `--dump`를 붙여 다시 설치하면 입력이 `~/.claude/cc-usage-line-input.json`에 저장됩니다. 작업 폴더 경로와 세션 ID도 들어 있으니 공유할 때는 지우고 보내세요. 다 봤으면 `--dump` 없이 다시 설치하세요.

**색이 이상해요.** 트루컬러를 지원하는 터미널이 필요합니다. Windows Terminal, iTerm2, 대부분의 최신 터미널은 지원합니다.

## 제거

```bash
cc-usage-line uninstall
uv tool uninstall cc-usage-line
```

## 캐릭터 만들기

할아버지는 첫 번째 캐릭터일 뿐입니다. 캐릭터는 스프라이트 텍스트 파일과 `character.json`이 든 **폴더 하나**이고, 코드를 고칠 필요가 없습니다. 만드는 법은 [docs/CHARACTERS.md](docs/CHARACTERS.md)에 있습니다. 새 캐릭터 PR 환영합니다.

## 개발

```bash
git clone https://github.com/sinzzanggu/cc-usage-line
cd cc-usage-line
uv run --with pytest pytest -q
```

상태줄 입력을 직접 넣어 볼 수 있습니다.

```bash
echo '{"rate_limits":{"five_hour":{"used_percentage":34},"seven_day":{"used_percentage":15}}}' | cc-usage-line
```

미리보기 GIF 만들기와 배포 절차는 [docs/RELEASING.md](docs/RELEASING.md)에 있습니다. 바뀐 내용은 [CHANGELOG.md](CHANGELOG.md)에 정리합니다.

## License

MIT
