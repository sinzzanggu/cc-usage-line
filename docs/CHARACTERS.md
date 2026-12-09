# 캐릭터 만들기

캐릭터는 `src/cc_usage_line/characters/<이름>/` 폴더 하나입니다. 엔진은 캐릭터가 누구인지 모르고, 이 폴더에 든 그림·장면·멘트만 읽습니다. 코드를 고칠 필요는 없습니다.

가장 빠른 시작은 할아버지를 복사하는 것입니다.

```bash
cp -r src/cc_usage_line/characters/grandpa src/cc_usage_line/characters/mycat
uv run cc-usage-line demo --character mycat --lang ko
```

## 폴더 구조

```
mycat/
├── character.json   이름, 팔레트, 장면(scenes), 멘트(lines)
├── stand.txt        서 있기            (필수)
├── step.txt         걷기 두 번째 프레임 (필수)
├── poke_hi.txt      위쪽(5h) 게이지 치기 (필수)
├── poke_lo.txt      아래쪽(7d) 게이지 치기 (필수)
├── fishing.txt      낚시하기 (선택: 있으면 낚시·어항이 켜짐)
├── catch.txt        잡은 걸 들어 보이기 (선택: fishing과 함께)
├── compress_a.txt   압축 장면에서 쓰는 그림 (선택: 이름 자유, scenes에서 참조)
└── ...              장면에서 쓰는 그림은 이름 자유 (sweat, angry, doze 등)
```

## 스프라이트

한 줄이 픽셀 한 줄이고, 글자 하나가 픽셀 하나입니다. 글자는 `character.json`의 팔레트 키이고, `.`은 투명입니다.

```
...SSSS...
..HSSSSH..
..HSGSGs..
...HHHHH..
..KKkKKW..
..KKkKKSC.
...P..P.C.
...F..F.C.
```

- 모든 그림은 같은 크기여야 하고, **높이는 짝수**여야 합니다. 터미널 한 줄에 반블록(`▀▄`)으로 픽셀 두 줄을 그리기 때문입니다.
- 할아버지는 10×8 픽셀, 즉 터미널 10칸 × 4줄입니다. 상태줄이 4줄이라 높이 8이 가장 잘 맞습니다.
- 오른쪽을 보는 모습으로 그립니다. 왼쪽을 볼 때는 엔진이 좌우를 뒤집습니다.
- `poke_hi`는 지팡이(또는 손·꼬리) 끝이 **3~4번째 픽셀 줄**에, `poke_lo`는 **5~6번째 픽셀 줄**에 오른쪽 끝까지 닿아야 각각 5h, 7d 게이지를 치는 것처럼 보입니다.

## character.json

```json
{
  "name": "mycat",
  "display": {"ko": "고양이", "en": "Cat"},
  "author": "your-github-id",
  "size": [10, 8],
  "palette": {"O": [255, 180, 90], "E": [40, 40, 40]},
  "scenes": { ... },
  "lines": { "ko": { ... }, "en": { ... } }
}
```

### scenes: 기분별 동작

기분마다 1초에 한 칸씩 넘어가는 프레임 목록입니다. 끝나면 처음부터 반복합니다.

```json
"calm": ["walk_in", ["poke", "far", true], ["stand", "far"], ["stand", "far"], "walk_out"]
```

| 항목 | 뜻 |
|---|---|
| `"walk_in"` | `stand`와 `step`을 번갈아 왼쪽 끝에서 게이지 앞까지 걸어감 |
| `"walk_out"` | 반대로 돌아옴 (왼쪽을 보며) |
| `["그림", "home"\|"far"]` | 한 프레임. `home`은 왼쪽 끝, `far`는 게이지 바로 앞 |
| `["그림", "far", true]` | 이 프레임에 게이지를 침 (맞은 게이지가 한 칸 움찔) |
| `["그림", "home", false, true]` | 좌우 반전 |

그림 이름 `"poke"`는 치는 게이지에 따라 `poke_hi`나 `poke_lo`로 바뀝니다.

필요한 기분:

| 기분 | 언제 |
|---|---|
| `calm` | 여유 |
| `worry` | 주의 (속도가 빠름) |
| `panic` | 위험 (리셋 전에 바닥날 것) |
| `empty` | 소진 (99% 이상) |
| `sleep` | 데이터 없음 |
| `waiting` | 권한 확인을 기다리는 중 |
| `idle` | 응답이 끝나고 가만히 있음 |
| `fishing`, `catch` | 낚시 중, 잡은 걸 들어 보임 (선택) |
| `compacting`, `compacted` | 컨텍스트 압축 중, 압축 끝 (선택) |

### lines: 멘트

언어별, 종류별 멘트 목록입니다. 여러 개를 넣으면 8초 이상씩 돌아가며 나옵니다.

| 종류 | 언제 |
|---|---|
| `calm` `worry` `panic` `empty` `sleep` `waiting` `idle` | 기분 그대로 |
| `tight` | 주의 중에서도 리셋 직전에 아슬아슬하게 바닥날 때 |
| `ctx_high` `ctx_full` | 컨텍스트 80%, 95% 이상 |
| `rest_2h` `rest_4h` | 쉬지 않고 2시간, 4시간 이상 |
| `fishing` | 낚시 중 |
| `catch` `big` `rare` `junk` `miss` | 잡음 / 월척 / 보물 / 쓰레기 / 허탕 |
| `compacting` | 압축 중 |
| `compacted` | 압축 끝 (전후 숫자를 모를 때) |
| `compacted_num` | 압축 끝, 전후 숫자를 알 때. 있으면 이것만 나옴 |

멘트에 넣을 수 있는 값:

| 값 | 예 | 쓰이는 곳 |
|---|---|---|
| `{gap}` | `1시간 10분` | 리셋보다 얼마나 먼저 바닥나는지 (`panic`, `tight`) |
| `{proj}` | `92` | 리셋 때 예상 사용률 (`worry`) |
| `{reset}` | `42분 뒤` | 리셋까지 (`empty`) |
| `{ctx}` | `88` | 컨텍스트 사용률 (`ctx_*`) |
| `{catch}` | `잉어` | 잡은 것 이름 (`catch` 등) |
| `{ctx_from}` | `88` | 압축 전 컨텍스트 사용률 (`compacted_num`, `{ctx}`가 압축 후) |

값이 없는 상황에서는 그 값을 쓰는 멘트를 자동으로 건너뜁니다. 그래서 `panic`에는 `{gap}`이 없는 멘트도 하나쯤 넣어 두는 게 좋습니다.

## 확인하기

로더가 크기·팔레트·필수 그림·장면을 검사하고, 틀리면 어느 파일의 무엇이 틀렸는지 알려줍니다.

```bash
uv run cc-usage-line characters                        # 목록에 나오는지
uv run cc-usage-line demo --character mycat --lang ko  # 장면을 돌려보기
uv run --with pytest pytest -q                         # 테스트
```

미리보기 GIF로도 확인할 수 있습니다.

```bash
uv run --with pillow python tools/preview.py --font <한글 폰트 경로> --character mycat --width 100 -o mycat.gif
```

## 지켜 주세요

- 직접 그린 오리지널 캐릭터만 받습니다. 다른 작품의 캐릭터나 마스코트를 닮게 그리지 말아 주세요.
- 멘트는 짧게. 길면 게이지 쪽으로 넘어가 잘립니다. 한국어 기준 20자 안팎이 적당합니다.
