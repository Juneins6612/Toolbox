"""`tester.py` 와 `manager.py` 가 함께 쓰는 것 - 도구 읽기, `HUB` 에 배치, 검사, 결과 파일

git 의 작업 폴더, index, 브랜치는 변경하지 않음
"""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

HUB = "HUB"

#: 저장소의 최상위 폴더
ROOT = Path(__file__).resolve().parents[1]

#: 테스트 결과 파일
RESULTS = ".utils/test_results.toml"

#: 도구 이름 - `feat/...` 같은 다른 브랜치를 거절
_NAME = re.compile(r"[a-z][a-z0-9_]*")

#: 다른 도구에 대한 의존의 주소
_ADDRESS = re.compile(rf"@{HUB}#subdirectory=(\w+)$")


class Refused(Exception):
    """테스트하거나 병합할 수 없는 요청"""


# ── git ──────────────────────────────────────────────────────────────────────
class Git:
    """저장소 하나에 대한 git 명령"""

    def __init__(self, repo: Path) -> None:
        self.repo = repo

    def Read(self, *args: str, data: bytes | None = None) -> bytes:
        """명령의 표준 출력

        Raises:
            CalledProcessError: 명령의 실패
        """
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            input=data, stdout=subprocess.PIPE, check=True).stdout

    def Text(self, *args: str, data: bytes | None = None) -> str:
        """명령의 표준 출력 - 앞뒤 공백을 뺀 문자열"""
        return self.Read(*args, data=data).decode().strip()

    def Has(self, name: str) -> bool:
        """`name` 이 가리키는 객체가 있는지"""
        return subprocess.run(
            ["git", "-C", str(self.repo), "cat-file", "-e", name],
            stderr=subprocess.DEVNULL).returncode == 0


# ── 도구 ─────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Tool:
    """도구 하나의 상태

    Attributes:
        name: 도구, 브랜치, `HUB` 의 폴더, 패키지의 이름
        commit: 도구 브랜치의 커밋 - `HUB` 에서 읽은 도구는 마지막에 병합된 커밋
        tree: 도구 폴더의 git tree
        version: `pyproject.toml` 의 버전
        requires: 의존하는 도구 -> 허용 버전
        packages: 도구가 아닌 의존 - 테스트용 의존 포함
    """

    name: str
    commit: str
    tree: str
    version: Version
    requires: dict[str, SpecifierSet]
    packages: tuple[str, ...]


def Read_tool(git: Git, name: str, tree: str, commit: str) -> Tool:
    """git tree 의 `pyproject.toml` 을 읽어 도구로 변환

    Raises:
        Refused: `pyproject.toml` 이 없음, 다른 패키지 이름,
            의존 주소와 `[tool.hub.requires]` 의 도구가 다름
    """
    if not git.Has(f"{tree}:pyproject.toml"):
        raise Refused(f"{name}: no pyproject.toml")
    _data = tomllib.loads(git.Text("show", f"{tree}:pyproject.toml"))
    _project = _data["project"]
    if _project["name"] != name:
        raise Refused(f"{name}: package name is {_project['name']!r}")

    _requires = _data.get("tool", {}).get("hub", {}).get("requires", {})
    _linked: set[str] = set()
    _packages: list[str] = []
    for _text in _project.get("dependencies", []):
        _address = _ADDRESS.search(Requirement(_text).url or "")
        if _address is None:
            _packages.append(_text)
        else:
            _linked.add(_address[1])
    if _linked != set(_requires):
        raise Refused(
            f"{name}: tools in dependencies {sorted(_linked)} "
            f"differ from [tool.hub.requires] {sorted(_requires)}")
    _packages += _project.get("optional-dependencies", {}).get("dev", ["pytest"])
    return Tool(
        name, commit, tree, Version(_project["version"]),
        {_k: SpecifierSet(_v) for _k, _v in _requires.items()}, tuple(_packages))


def Read_branch(git: Git, name: str, ref: str) -> Tool:
    """도구 브랜치를 읽음

    Raises:
        Refused: 도구 이름이 아님, 없는 브랜치, `Read_tool` 과 같음
    """
    if _NAME.fullmatch(name) is None:
        raise Refused(f"{name!r} is not a tool name")
    if not git.Has(ref):
        raise Refused(f"{name}: no branch {ref}")
    return Read_tool(
        git, name, git.Text("rev-parse", f"{ref}^{{tree}}"), git.Text("rev-parse", ref))


def Read_hub(git: Git, ref: str) -> dict[str, Tool]:
    """`HUB` 에 있는 도구 - `pyproject.toml` 이 있는 최상위 폴더"""
    return {
        _name: Read_tool(git, _name, _sha, _Merged(git, ref, _name))
        for _name, (_kind, _sha) in _Entries(git, ref).items()
        if _kind == "040000 tree" and git.Has(f"{_sha}:pyproject.toml")}


def _Merged(git: Git, ref: str, name: str) -> str:
    """`HUB` 에 마지막으로 병합된 도구 브랜치의 커밋 - 병합 커밋의 두 번째 부모"""
    _merge = git.Text("log", "-1", "--merges", "--first-parent", "--format=%H", ref, "--", name)
    return git.Text("rev-parse", f"{_merge}^2")


def _Entries(git: Git, tree: str) -> dict[str, tuple[str, str]]:
    """tree 의 최상위 항목 - 이름 -> (mode 와 종류, sha)"""
    _out = {}
    for _line in git.Read("ls-tree", "-z", tree).decode().split("\0")[:-1]:
        _head, _name = _line.split("\t", 1)
        _kind, _sha = _head.rsplit(" ", 1)
        _out[_name] = (_kind, _sha)
    return _out


def Put(git: Git, tree: str, tool: Tool) -> str:
    """`HUB` 의 tree 에서 도구 폴더 하나를 교체한 새 tree

    Raises:
        Refused: 넣은 폴더가 브랜치와 다름, 다른 항목이 바뀜
    """
    return _Replace(git, tree, tool.name, ("040000 tree", tool.tree))


def Put_file(git: Git, tree: str, name: str, text: str) -> str:
    """`HUB` 의 tree 에서 최상위 파일 하나를 교체한 새 tree

    Raises:
        Refused: `Put` 과 같음
    """
    _sha = git.Text("hash-object", "-w", "--stdin", data=text.encode())
    return _Replace(git, tree, name, ("100644 blob", _sha))


def _Replace(git: Git, tree: str, name: str, entry: tuple[str, str]) -> str:
    """최상위 항목 하나를 교체한 새 tree - 나머지가 그대로인지 확인"""
    _want = {**_Entries(git, tree), name: entry}
    _lines = "".join(f"{_k} {_sha}\t{_name}\0" for _name, (_k, _sha) in _want.items())
    _new = git.Text("mktree", "-z", data=_lines.encode())
    if _Entries(git, _new) != _want:
        raise Refused(f"{name}: not placed as expected")
    return _new


# ── 검사 ─────────────────────────────────────────────────────────────────────
def Order(tools: dict[str, Tool]) -> list[str]:
    """의존이 먼저 오는 순서

    Raises:
        Refused: 서로 의존하는 도구
    """
    _graph = {_n: sorted(set(tools[_n].requires) & set(tools)) for _n in sorted(tools)}
    try:
        return list(TopologicalSorter(_graph).static_order())
    except CycleError as _e:
        raise Refused(f"tools depend on each other: {' -> '.join(_e.args[1])}") from _e


def Scope(tools: dict[str, Tool], requested: list[str]) -> list[str]:
    """테스트할 도구 - 요청한 도구와 그것에 의존하는 모든 도구, 의존이 먼저"""
    _out: list[str] = []
    for _name in Order(tools):
        if _name in requested or set(tools[_name].requires) & set(_out):
            _out.append(_name)
    return _out


def Check_requires(tools: dict[str, Tool], scope: list[str], requested: list[str]) -> None:
    """범위 안의 도구마다 의존하는 도구의 버전을 검사

    Raises:
        Refused: 없는 도구, 허용하지 않는 버전, 주소 없이 적은 도구
    """
    _known = {canonicalize_name(_n) for _n in tools}
    for _name in scope:
        _tool = tools[_name]
        for _text in _tool.packages:
            if canonicalize_name(Requirement(_text).name) in _known:
                raise Refused(f"{_name}: {_text!r} is a tool - use its @{HUB} address")
        for _dep, _allowed in _tool.requires.items():
            if _dep not in tools:
                raise Refused(f"{_name}: needs {_dep}, not in {HUB} - request {_dep} together")
            _got = tools[_dep].version
            if not _allowed.contains(_got, prereleases=True):
                _other = _dep if _name in requested else _name
                raise Refused(
                    f"{_name} {_tool.version}: allows {_dep}{_allowed}, got {_got}"
                    f" - request {_other} together")


def Needs(tools: dict[str, Tool], name: str) -> list[str]:
    """의존하는 모든 도구 - 의존이 먼저"""
    _found: set[str] = set()
    _todo = list(tools[name].requires)
    while _todo:
        _next = _todo.pop()
        if _next not in _found:
            _found.add(_next)
            _todo += tools[_next].requires
    return [_n for _n in Order(tools) if _n in _found]


# ── 테스트 결과 ──────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Result:
    """도구 하나의 마지막 테스트 결과

    Attributes:
        version: 테스트한 버전
        commit: 테스트한 도구 브랜치의 커밋 - 참고용, 같은 내용인지는 `tree` 로 판단
        tree: 테스트한 도구 폴더의 git tree - 버전이 같아도 내용이 다르면 구분
        passed: 통과했는지
        summary: 테스트의 마지막 줄 또는 실패한 단계
        tested: 테스트한 날짜
        depends: 함께 설치한 도구 -> 버전
    """

    version: str
    commit: str
    tree: str
    passed: bool
    summary: str
    tested: str
    depends: dict[str, str]


def Read_results(text: str) -> dict[str, Result]:
    """결과 파일의 내용 -> 도구마다의 결과"""
    return {_name: Result(**_fields) for _name, _fields in tomllib.loads(text).items()}


def Dump_results(results: dict[str, Result]) -> str:
    """도구마다의 결과 -> 결과 파일의 내용"""
    _out = "# `.utils/tester.py` 가 작성 - 직접 수정 금지\n"
    for _name, _r in sorted(results.items()):
        _depends = ", ".join(f"{_k} = {json.dumps(_v)}" for _k, _v in sorted(_r.depends.items()))
        _out += (
            f"\n[{_name}]\n"
            f"version = {json.dumps(_r.version)}\n"
            f"passed = {json.dumps(_r.passed)}\n"
            f"summary = {json.dumps(_r.summary, ensure_ascii=False)}\n"
            f"tested = {json.dumps(_r.tested)}\n"
            f"depends = {{ {_depends} }}\n"
            f"commit = {json.dumps(_r.commit)}\n"
            f"tree = {json.dumps(_r.tree)}\n")
    return _out
