"""로컬 도구 브랜치를 테스트하고 결과를 `.utils/test_results.toml` 에 저장

- 사용 : `python .utils/tester.py <도구> ...`
- 도구를 넣은 임시 `HUB` 에서, 도구마다 새 환경에 설치해 테스트
- 결과 파일 외에는 변경하지 않음
"""

from __future__ import annotations

import argparse
import io
import os
import subprocess
import sys
import tarfile
import tempfile
from datetime import date
from pathlib import Path

from _tool import (
    HUB,
    RESULTS,
    ROOT,
    Check_requires,
    Dump_results,
    Git,
    Needs,
    Put,
    Read_branch,
    Read_hub,
    Read_results,
    Refused,
    Result,
    Scope,
    Tool,
)

#: 설치된 도구가 테스트 환경의 것인지 확인하고 import
_IMPORT = """
import importlib, importlib.util, pathlib, sys
spec = importlib.util.find_spec(sys.argv[1])
if spec is None:
    sys.exit(f"{sys.argv[1]}: not installed")
at = next(iter(spec.submodule_search_locations or [spec.origin]))
if not pathlib.Path(at).is_relative_to(sys.prefix):
    sys.exit(f"{sys.argv[1]}: imported from outside the test environment - {at}")
importlib.import_module(sys.argv[1])
"""


def Test(git: Git, tree: str, tools: dict[str, Tool], scope: list[str],
         reuse: bool) -> dict[str, Result]:
    """임시 `HUB` 를 만들어 범위 안의 도구를 차례로 테스트 - 실패해도 나머지를 계속

    Args:
        tree: 요청한 도구를 넣은 `HUB` 의 tree
        reuse: 지금 환경의 패키지를 재사용하는지 - False 면 모두 새로 설치
    """
    _out: dict[str, Result] = {}
    with tempfile.TemporaryDirectory(prefix="hub_") as _temp:
        _root = Path(_temp) / "root"
        with tarfile.open(fileobj=io.BytesIO(git.Read("archive", tree))) as _tar:
            _tar.extractall(_root, filter="data")
        for _name in scope:
            _tool = tools[_name]
            print(f"== test {_name} {_tool.version}", flush=True)
            _passed, _summary = _Test_tool(
                _root, Path(_temp) / "env" / _name, tools, _name, reuse)
            _out[_name] = Result(
                str(_tool.version), _tool.commit, _tool.tree, _passed, _summary,
                date.today().isoformat(),
                {_n: str(tools[_n].version) for _n in Needs(tools, _name)})
    return _out


def _Test_tool(root: Path, env: Path, tools: dict[str, Tool], name: str,
               reuse: bool) -> tuple[bool, str]:
    """도구 하나를 새 환경에 설치해 테스트 - `tests/` 가 없으면 import 만 확인

    Returns:
        (통과했는지, 테스트의 마지막 줄 또는 실패한 단계)
    """
    _all = [*Needs(tools, name), name]
    _python = str(env / "bin" / "python")
    _pip = [_python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    _system = ["--system-site-packages"] if reuse else []
    _offline = ["--no-build-isolation", "--ignore-installed"] if reuse else []

    _steps = [("environment", [sys.executable, "-m", "venv", *_system, str(env)], None)]
    if not reuse:
        _packages = sorted({_p for _n in _all for _p in tools[_n].packages})
        _steps.append(("packages", [*_pip, *_packages], None))
    # 도구끼리의 의존은 주소 대신 임시 `HUB` 의 폴더로 - 주소는 병합 전의 `HUB` 를 가리킴
    _steps.append(
        ("install", [*_pip, "--no-deps", *_offline, *(str(root / _n) for _n in _all)], None))
    _steps += [("import", [_python, "-P", "-c", _IMPORT, _n], root) for _n in _all]
    if (root / name / "tests").is_dir():
        _steps.append(("tests", [_python, "-P", "-m", "pytest", "-q"], root / name))

    _last = ""
    for _step, _command, _at in _steps:
        _ok, _last = _Call(_command, _at)
        if not _ok:
            return False, f"{_step} failed - {_last}"
    return True, _last or "import only"


def _Call(command: list[str], at: Path | None) -> tuple[bool, str]:
    """테스트 환경의 명령 하나를 실행 - 출력은 그대로 터미널에

    Returns:
        (종료 코드가 0 인지, 출력의 마지막 줄)
    """
    _env = {_k: _v for _k, _v in os.environ.items() if _k not in ("PYTHONPATH", "PYTHONHOME")}
    _env["PYTHONNOUSERSITE"] = "1"
    _last = ""
    with subprocess.Popen(
            command, cwd=at, env=_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True) as _run:
        for _line in _run.stdout:
            print(_line, end="", flush=True)
            _last = _line.strip() or _last
    return _run.returncode == 0, _last


def Run_test(git: Git, names: list[str], reuse: bool) -> bool:
    """로컬 브랜치를 테스트하고 결과 파일을 갱신 - 커밋하지 않은 변경은 테스트하지 않음

    Returns:
        모두 통과했는지

    Raises:
        Refused: `Read_branch`, `Check_requires`, `Put` 과 같음
    """
    _new = {_n: Read_branch(git, _n, f"refs/heads/{_n}") for _n in names}
    _tools = {**Read_hub(git, f"refs/heads/{HUB}"), **_new}
    _scope = Scope(_tools, names)
    Check_requires(_tools, _scope, names)
    _tree = f"refs/heads/{HUB}^{{tree}}"
    for _tool in _new.values():
        _tree = Put(git, _tree, _tool)
    _results = Test(git, _tree, _tools, _scope, reuse)

    _file = git.repo / RESULTS
    _old = Read_results(_file.read_text(encoding="utf-8")) if _file.exists() else {}
    _file.write_text(Dump_results({**_old, **_results}), encoding="utf-8")
    for _name, _r in _results.items():
        print(f"{'passed' if _r.passed else 'FAILED'}: {_name} {_r.version} - {_r.summary}")
    return all(_r.passed for _r in _results.values())


def Main(argv: list[str] | None = None) -> int:
    """명령줄 실행

    Returns:
        종료 코드 - 거절하거나 테스트에 실패하면 1
    """
    _parser = argparse.ArgumentParser(description=f"test local tool branches, write {RESULTS}")
    _parser.add_argument("tools", nargs="+", metavar="tool")
    _parser.add_argument(
        "--reuse-env", action="store_true", help="reuse packages of this environment")
    _args = _parser.parse_args(argv)
    try:
        return 0 if Run_test(
            Git(ROOT), list(dict.fromkeys(_args.tools)), _args.reuse_env) else 1
    except Refused as _e:
        print(f"refused: {_e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(Main())
