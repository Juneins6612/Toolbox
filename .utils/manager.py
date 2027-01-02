"""테스트를 통과한 원격의 도구 브랜치를 `HUB` 에 병합하고 태그와 `README.md` 의 버전을 갱신

- 사용 : `python .utils/manager.py --remote origin` - Action 이 실행
- 원격 `HUB` 의 `.utils/test_results.toml` 과 도구 브랜치의 버전, 내용을 비교
- 로컬 브랜치와 작업 폴더는 변경하지 않음
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date

from packaging.version import Version

from _tool import (
    HUB,
    RESULTS,
    ROOT,
    Check_requires,
    Git,
    Needs,
    Put,
    Put_file,
    Read_branch,
    Read_hub,
    Read_results,
    Refused,
    Result,
    Scope,
    Tool,
)

#: `HUB` 에 병합할 수 있는 가장 낮은 버전
_LOWEST = Version("1.0.0")

#: 병합된 버전을 적는 파일 - 도구의 표는 `브랜치 | 도구 | HUB 버전`
_README = "README.md"


def _Tag(tool: Tool) -> str:
    """`<도구>-v<MAJOR>.<MINOR>` - PATCH 가 오르면 같은 태그를 새 커밋으로 이동"""
    return f"{tool.name}-v{tool.version.major}.{tool.version.minor}"


def Write_version(text: str, tool: Tool) -> str:
    """`README.md` 의 표에서 도구의 마지막 칸을 병합하는 버전, 날짜, 커밋으로 교체

    Raises:
        Refused: 표에 도구의 행이 없음
    """
    _cell = f" {tool.version} ({date.today().isoformat()}, `{tool.commit[:7]}`) |"
    _text, _count = re.subn(
        rf"^(\| `{tool.name}` \|[^|\n]*\|)[^|\n]*\|$", lambda _m: _m[1] + _cell, text, flags=re.M)
    if _count != 1:
        raise Refused(f"{tool.name}: needs one row `branch | tool | version` in {_README}")
    return _text


def Is_tested(tools: dict[str, Tool], name: str, result: Result | None) -> bool:
    """지금의 도구와 의존하는 도구의 버전으로 통과한 결과인지"""
    return (
        result is not None and result.passed and result.tree == tools[name].tree
        and result.depends == {_n: str(tools[_n].version) for _n in Needs(tools, name)})


def Run_merge(git: Git, remote: str) -> None:
    """원격 `HUB` 의 결과 파일을 보고 통과한 도구를 병합, 커밋과 태그를 push

    병합 커밋마다 도구 폴더와 `README.md` 의 버전을 함께 변경

    `HUB` 와 내용이 같은 도구, 1.0.0 보다 낮은 도구, 통과하지 못한 도구는 제외

    Raises:
        Refused: 테스트한 내용과 다른 브랜치, `HUB` 보다 높지 않은 버전,
            함께 테스트하지 않은 도구, push 의 실패, `Check_requires`, `Write_version` 과 같음
    """
    git.Read("fetch", "--quiet", remote, f"+refs/heads/*:refs/remotes/{remote}/*")
    _base = git.Text("rev-parse", f"refs/remotes/{remote}/{HUB}")
    if not git.Has(f"{_base}:{RESULTS}"):
        raise Refused(f"no {RESULTS} in {HUB}")
    _results = Read_results(git.Text("show", f"{_base}:{RESULTS}"))
    _old = Read_hub(git, _base)
    _new: dict[str, Tool] = {}
    for _name, _result in _results.items():
        _tool = Read_branch(git, _name, f"refs/remotes/{remote}/{_name}")
        if _name in _old and _old[_name].tree == _tool.tree:
            print(f"skip: {_name} {_tool.version} - already in {HUB}")
        elif not _result.passed:
            print(f"skip: {_name} {_result.version} - {_result.summary}")
        elif (_result.version, _result.tree) != (str(_tool.version), _tool.tree):
            raise Refused(
                f"{_name}: branch {_tool.version} differs from the tested {_result.version}"
                " - test and push again")
        elif _tool.version < _LOWEST:
            print(f"skip: {_name} {_tool.version} - below {_LOWEST}")
        elif _name in _old and _tool.version <= _old[_name].version:
            raise Refused(
                f"{_name} {_tool.version}: not higher than {_old[_name].version} in {HUB}")
        else:
            _new[_name] = _tool
    if not _new:
        print("nothing to merge")
        return

    _tools = {**_old, **_new}
    _scope = Scope(_tools, list(_new))
    Check_requires(_tools, _scope, list(_new))
    for _name in _scope:
        if not Is_tested(_tools, _name, _results.get(_name)):
            raise Refused(f"{_name}: not tested with the tools to merge - test again")

    if not git.Has(f"{_base}:{_README}"):
        raise Refused(f"no {_README} in {HUB}")
    _readme = git.Read("show", f"{_base}:{_README}").decode()
    _tree, _head, _refs = f"{_base}^{{tree}}", _base, []
    for _name in (_n for _n in _scope if _n in _new):
        _tool = _new[_name]
        _readme = Write_version(_readme, _tool)
        _tree = Put_file(git, Put(git, _tree, _tool), _README, _readme)
        _head = git.Text(
            "commit-tree", _tree, "-p", _head, "-p", _tool.commit,
            "-m", f"chore: {_name} {_tool.version} 병합")
        _refs.append(f"+{_head}:refs/tags/{_Tag(_tool)}")
    # `HUB` 의 강제 push 금지 - 그사이 바뀐 `HUB` 를 덮어쓰지 않아야 함, 강제는 태그만
    try:
        git.Read("push", "--atomic", remote, f"{_head}:refs/heads/{HUB}", *_refs)
    except subprocess.CalledProcessError as _e:
        raise Refused(f"push failed - {HUB} may have changed, run again") from _e
    for _tool in _new.values():
        print(f"merged: {_tool.name} {_tool.version}, tag {_Tag(_tool)}")


def Main(argv: list[str] | None = None) -> int:
    """명령줄 실행

    Returns:
        종료 코드 - 거절하면 1
    """
    _parser = argparse.ArgumentParser(description=f"merge the tested tool branches into {HUB}")
    _parser.add_argument("--remote", required=True)
    try:
        Run_merge(Git(ROOT), _parser.parse_args(argv).remote)
    except Refused as _e:
        print(f"refused: {_e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(Main())
