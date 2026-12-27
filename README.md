# ToolBox

Python 도구 모음 - 도구마다 브랜치 하나, `HUB` 는 도구를 통합하는 브랜치

| 브랜치 | 도구 |
| --- | --- |
| `python_toolbox` | 데이터 구조 선언, 파일 입출력, 설정, job 실행, 로그 |
| `ui_toolbox` | yaml 로 Qt 화면을 만드는 라이브러리 |

- 도구의 구조와 쓰는 법은 그 브랜치의 `README.md`
- 병합은 테스트를 통과한 도구만 - 결과는 `test_results.toml`
- 태그는 `<도구>-v<MAJOR>.<MINOR>` - PATCH 가 오르면 같은 태그가 이동

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `python .utils/tester.py <도구> ...` | 로컬 도구 브랜치를 테스트하고 결과를 저장 | Python 3.11, packaging |
| `.github/workflows/hub.yml` | 결과가 push 되면 `.utils/manager.py` 로 병합, 태그 갱신 | GitHub Actions |
| `pytest .utils` | `.utils/` 의 흐름 테스트 | pytest, setuptools |
