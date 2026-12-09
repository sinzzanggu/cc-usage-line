# 배포와 미리보기 (메인테이너용)

## 미리보기 GIF

README의 GIF는 실제 상태줄과 같은 화면 데이터로 그립니다. 그림이나 멘트를 바꿨다면 다시 만들어 주세요.

```bash
uv run --with pillow python tools/preview.py --font <한글 폰트 경로> --width 100 -o docs/buddy.gif
```

리눅스라면 보통 `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`에 `--font-index 1`을 씁니다.

## PyPI 배포

`v*` 태그를 푸시하면 GitHub Actions가 테스트한 뒤 PyPI에 올립니다. 토큰 대신 [Trusted Publishing](https://docs.pypi.org/trusted-publishers/)을 씁니다.

처음 한 번만:

1. PyPI → 계정 메뉴 → Publishing → *Add a new pending publisher*
   - PyPI Project Name: `cc-usage-line`
   - Owner: `sinzzanggu`, Repository: `cc-usage-line`
   - Workflow name: `publish.yml`, Environment name: `pypi`
2. GitHub 저장소 → Settings → Environments → `pypi` 만들기

배포할 때마다:

1. `pyproject.toml`과 `src/cc_usage_line/__init__.py`의 버전을 올리고, `CHANGELOG.md`에 적고, 커밋
2. 태그 푸시

   ```bash
   git tag v0.6.0 && git push origin v0.6.0
   ```

   태그와 `pyproject.toml`의 버전이 다르면 워크플로가 멈춥니다.

PyPI에 처음 올라간 뒤에는 README의 설치 명령을 `uv tool install cc-usage-line`, `uvx cc-usage-line demo`로 바꾸고 PyPI 배지를 다시 넣어 주세요.
