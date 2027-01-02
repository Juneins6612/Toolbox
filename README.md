# ToolBox

Python 도구 모음 - 도구마다 브랜치 하나, `HUB` 는 도구를 통합하는 브랜치

| 브랜치 | 도구 | `HUB` 버전 |
| --- | --- | --- |
| `python_toolbox` | 데이터 구조 선언, 파일 입출력, 설정, job 실행, 로그 | 1.0.2 (2027-01-01, `4d4f25b`) |
| `ui_toolbox` | yaml 로 Qt 화면을 만드는 라이브러리 | 1.0.2 (2027-01-01, `e0d5d45`) |

- 도구의 구조와 쓰는 법은 그 브랜치의 `README.md`
- 병합은 테스트를 통과한 도구만 - 결과는 `.utils/test_results.toml`
- `HUB` 버전은 병합할 때 자동으로 갱신 - 버전 (병합한 날, 도구 브랜치의 커밋)
- 태그는 `<도구>-v<MAJOR>.<MINOR>` - PATCH 가 오르면 같은 태그가 이동

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `python .utils/tester.py <도구> ...` | 로컬 도구 브랜치를 테스트하고 결과를 저장 | Python 3.11, packaging |
| `.github/workflows/hub.yml` | 결과가 push 되면 `.utils/manager.py` 로 병합, 태그와 위 표의 버전 갱신 | GitHub Actions |
| `pytest .utils` | `.utils/` 의 흐름 테스트 | pytest, setuptools |
