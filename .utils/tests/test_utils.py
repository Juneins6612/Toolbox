"""`tester.py` 와 `manager.py` 의 흐름 - 가짜 도구를 테스트해 결과 파일을 만들고, 그것을 보고 병합

입력 파일 없음 - 원격과 작업용 저장소는 `tmp_path` 에 생성
- `base_tool` : 의존 없음
- `top_tool` : `base_tool` 에 의존
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

_UTILS = Path(__file__).parents[1]

_PYPROJECT = """\
[build-system]
requires = ["setuptools>=77.0"]
build-backend = "setuptools.build_meta"
[project]
name = "{name}"
version = "{version}"
dependencies = [{depends}]
[tool.setuptools.packages.find]
include = ["{name}*"]
"""

_ADDRESS = '"base_tool @ git+https://example.invalid/x.git@HUB#subdirectory=base_tool"'


#: `top_tool` 의 행은 나중에 추가
_README = """\
# hub

| 브랜치 | 도구 | `HUB` 버전 |
| --- | --- | --- |
| `base_tool` | 의존 없음 | - |

`base_tool` 은 표 밖의 글
"""


class _Repo:
    """원격 저장소와 그것을 받은 작업용 저장소 - `.utils/` 는 작업용에 복사해 실행"""

    def __init__(self, root: Path) -> None:
        self.work, self.remote = root / "work", root / "remote.git"
        self.env = os.environ | {
            "GIT_CONFIG_GLOBAL": os.devnull, "PYTHONDONTWRITEBYTECODE": "1",
            **{f"GIT_{_who}_{_k}": _v for _who in ("AUTHOR", "COMMITTER")
               for _k, _v in (("NAME", "tester"), ("EMAIL", "tester@example.com"))}}
        subprocess.run(["git", "init", "-q", "--bare", "-b", "HUB", self.remote], check=True)
        subprocess.run(["git", "init", "-q", "-b", "HUB", self.work], check=True)
        self.Git("remote", "add", "origin", str(self.remote))
        (self.work / ".utils").mkdir()
        for _file in _UTILS.glob("*.py"):
            shutil.copy(_file, self.work / ".utils")
        (self.work / "README.md").write_text(_README, encoding="utf-8")
        self.Git("add", ".utils", "README.md")
        self.Git("commit", "-q", "-m", "hub")
        self.Git("push", "-q", "origin", "HUB")

    def Git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.work), *args], env=self.env, check=True,
            stdout=subprocess.PIPE, text=True).stdout.strip()

    def Tool(
        self, name: str, version: str, requires: str | None = None,
        depends: str | None = None, value: int = 1
    ) -> None:
        """도구 브랜치에 커밋 하나를 추가

        Args:
            requires: `base_tool` 의 허용 버전 - 없으면 의존 없음
            depends: 의존 주소 - 없으면 `requires` 에 맞춤
            value: 도구의 값 - 테스트는 1 을 기대
        """
        if depends is None:
            depends = _ADDRESS if requires else ""
        _text = _PYPROJECT.format(name=name, version=version, depends=depends)
        if requires:
            _text += f'[tool.hub.requires]\nbase_tool = "{requires}"\n'
        _at = self.work.parent / f"branch_{name}"
        if not _at.exists():
            self.Git("worktree", "add", "-q", "--orphan", "-b", name, str(_at))
        for _path, _body in (
                ("pyproject.toml", _text),
                (f"{name}/value.py", f"VALUE = {value}\n"),
                (f"tests/test_{name}.py",
                 f"from {name}.value import VALUE\n"
                 + ("from base_tool.value import VALUE as _\n" if requires else "")
                 + "\n\ndef test_value():\n    assert VALUE == 1\n")):
            (_at / _path).parent.mkdir(parents=True, exist_ok=True)
            (_at / _path).write_text(_body, encoding="utf-8")
        self.Git("-C", str(_at), "add", "-A")
        self.Git("-C", str(_at), "commit", "-q", "-m", f"{name} {version}")

    def Run(self, script: str, *args: str) -> tuple[int, str]:
        """`.utils/` 의 스크립트를 실행한 종료 코드와 출력"""
        _done = subprocess.run(
            [sys.executable, f".utils/{script}", *args], cwd=self.work, env=self.env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return _done.returncode, _done.stdout

    def Test(self, *tools: str) -> tuple[int, str]:
        return self.Run("tester.py", *tools, "--reuse-env")

    def Results(self) -> dict[str, dict]:
        return tomllib.loads((self.work / ".utils/test_results.toml").read_text(encoding="utf-8"))

    def Submit(self, *tools: str) -> tuple[int, str]:
        """결과 파일과 도구 브랜치를 push 하고 병합 - 끝나면 로컬 `HUB` 도 갱신"""
        self.Git("add", ".utils/test_results.toml", "README.md")
        self.Git("commit", "-q", "--allow-empty", "-m", "results")
        self.Git("push", "-q", "origin", "HUB", *tools)
        _out = self.Run("manager.py", "--remote", "origin")
        self.Git("fetch", "-q", "--tags", "--force", "origin")
        self.Git("merge", "-q", "--ff-only", "origin/HUB")
        return _out

    def Row(self, name: str, ref: str = "origin/HUB") -> str:
        """`README.md` 의 표에서 도구의 `HUB` 버전 칸"""
        (_line,) = (
            _l for _l in self.Git("show", f"{ref}:README.md").split("\n")
            if _l.startswith(f"| `{name}` |"))
        return _line.split("|")[3].strip()

    def Cell(self, name: str, version: str) -> str:
        """`name` 을 지금 병합했을 때의 칸"""
        _commit = self.Git("rev-parse", f"origin/{name}")
        return f"{version} ({date.today().isoformat()}, `{_commit[:7]}`)"

    def Version(self, name: str) -> str | None:
        """원격 `HUB` 에 있는 도구의 버전"""
        if name not in self.Git("ls-tree", "--name-only", "origin/HUB").split():
            return None
        return tomllib.loads(
            self.Git("show", f"origin/HUB:{name}/pyproject.toml"))["project"]["version"]


def test_utils(tmp_path: Path) -> None:
    _repo = _Repo(tmp_path)

    # step : 요청의 검사 - 도구 이름, 브랜치
    for _name, _text in (
            ("feat/base_tool", "is not a tool name"), ("HUB", "is not a tool name"),
            ("base_tool", "no branch")):
        _code, _out = _repo.Test(_name)
        assert _code == 1 and _text in _out, f"name: {_name} - {_out}"

    # step : 1.0.0 보다 낮은 도구 - 테스트는 가능, 병합은 제외
    _repo.Tool("base_tool", "0.9.0")
    _code, _out = _repo.Test("base_tool")
    assert _code == 0 and _repo.Results()["base_tool"]["passed"], f"low: {_out}"
    _code, _out = _repo.Submit("base_tool")
    assert _code == 0 and "below 1.0.0" in _out, f"low: {_out}"
    assert _repo.Version("base_tool") is None, "low: not merged"

    # step : 첫 병합 - 결과 파일의 내용, 폴더는 브랜치와 같음, 부모는 `HUB` 와 도구, 태그
    _repo.Tool("base_tool", "1.0.0")
    _code, _out = _repo.Test("base_tool")
    _result = _repo.Results()["base_tool"]
    assert _code == 0 and _result["version"] == "1.0.0", f"first: {_out}"
    assert _result["tree"] == _repo.Git("rev-parse", "base_tool^{tree}"), "first: tested tree"
    assert _result["commit"] == _repo.Git("rev-parse", "base_tool"), "first: tested commit"
    assert _result["summary"].startswith("1 passed"), f"first: {_result}"
    assert _repo.Git("status", "--porcelain") == "M .utils/test_results.toml", "first: results"
    _code, _out = _repo.Submit("base_tool")
    assert _code == 0 and "merged: base_tool 1.0.0, tag base_tool-v1.0" in _out, f"first: {_out}"
    assert _repo.Git("rev-parse", "origin/HUB:base_tool") == _result["tree"], "first: folder"
    assert _repo.Git("log", "-1", "--format=%s|%an", "origin/HUB^1") == "results|tester", "first"
    assert _repo.Git("rev-parse", "origin/HUB^2") == _repo.Git(
        "rev-parse", "origin/base_tool"), "first: second parent is the tool"
    assert _repo.Git("ls-tree", "--name-only", "origin/HUB").split() == [
        ".utils", "README.md", "base_tool"], "first: top-level files kept"
    assert _repo.Git("rev-parse", "base_tool-v1.0") == _repo.Git(
        "rev-parse", "origin/HUB"), "first: tag"
    assert _repo.Git("show", "origin/HUB:README.md") == _README.replace(
        "| - |", f"| {_repo.Cell('base_tool', '1.0.0')} |").strip(), "first: only the cell"

    # step : 바뀐 것이 없으면 병합도 없음
    _code, _out = _repo.Submit("base_tool")
    assert _code == 0 and "nothing to merge" in _out, f"again: {_out}"

    # step : 테스트한 뒤 바뀐 브랜치 - 버전이 같아도, 달라도 거절
    _repo.Tool("base_tool", "1.0.1")
    _code, _out = _repo.Submit("base_tool")
    assert _code == 1 and "differs from the tested" in _out, f"untested version: {_out}"
    _code, _out = _repo.Test("base_tool")
    _repo.Tool("base_tool", "1.0.1", value=2)
    _code, _out = _repo.Submit("base_tool")
    assert _code == 1 and "differs from the tested" in _out, f"untested content: {_out}"

    # step : 테스트 실패 - 결과에 기록, 병합은 제외
    _code, _out = _repo.Test("base_tool")
    _result = _repo.Results()["base_tool"]
    assert _code == 1 and not _result["passed"], f"tests: {_out}"
    assert _result["summary"].startswith("tests failed - 1 failed"), f"tests: {_result}"
    _code, _out = _repo.Submit("base_tool")
    assert _code == 0 and _repo.Version("base_tool") == "1.0.0", f"tests: {_out}"
    assert _repo.Row("base_tool").startswith("1.0.0 "), "tests: README keeps the merged version"

    # step : PATCH - 새 태그 없이 같은 태그를 이동
    _repo.Tool("base_tool", "1.0.2")
    _code, _out = _repo.Test("base_tool")
    _code, _out = _repo.Submit("base_tool")
    assert _code == 0 and _repo.Version("base_tool") == "1.0.2", f"patch: {_out}"
    assert _repo.Git("tag").split() == ["base_tool-v1.0"], "patch: no new tag"
    assert _repo.Git("rev-parse", "base_tool-v1.0") == _repo.Git(
        "rev-parse", "origin/HUB"), "patch: tag moved"
    assert _repo.Row("base_tool") == _repo.Cell("base_tool", "1.0.2"), "patch: README"

    # step : 버전을 올리지 않은 변경 - 테스트를 통과해도 거절
    _repo.Tool("base_tool", "1.0.2", depends='"packaging"')
    _code, _out = _repo.Test("base_tool")
    _code, _out = _repo.Submit("base_tool")
    assert _code == 1 and "not higher than 1.0.2" in _out, f"same version: {_out}"

    # step : 의존하는 도구 - 주소와 `[tool.hub.requires]` 가 다르면 거절, 맞으면 병합
    _repo.Tool("base_tool", "1.1.0")
    _repo.Tool("top_tool", "1.0.0", depends=_ADDRESS)
    _code, _out = _repo.Test("top_tool")
    assert _code == 1 and "differ from [tool.hub.requires]" in _out, f"requires: {_out}"
    _repo.Tool("top_tool", "1.0.0", requires=">=1.0.0,<2.0.0")
    _code, _out = _repo.Test("top_tool", "base_tool")
    assert _code == 0, f"dependent: {_out}"
    assert _out.index("== test base_tool") < _out.index("== test top_tool"), "dependent: order"
    assert _repo.Results()["top_tool"]["depends"] == {"base_tool": "1.1.0"}, "dependent: depends"
    _code, _out = _repo.Submit("top_tool", "base_tool")
    assert _code == 1 and "top_tool: needs one row" in _out, f"dependent: no row - {_out}"
    assert _repo.Version("base_tool") == "1.0.2", "dependent: nothing merged without the row"
    _file = _repo.work / "README.md"
    _file.write_text(_file.read_text(encoding="utf-8").replace(
        "\n\n`base_tool`", "\n| `top_tool` | `base_tool` 에 의존 | - |\n\n`base_tool`"),
        encoding="utf-8")
    _code, _out = _repo.Submit("top_tool", "base_tool")
    assert _code == 0 and _repo.Version("top_tool") == "1.0.0", f"dependent: {_out}"
    assert _repo.Git("log", "-2", "--first-parent", "--format=%s", "origin/HUB").split("\n") == [
        "chore: top_tool 1.0.0 병합", "chore: base_tool 1.1.0 병합"], "dependent: commits"
    assert _repo.Git("tag").split() == [
        "base_tool-v1.0", "base_tool-v1.1", "top_tool-v1.0"], "dependent: tags"
    for _name, _version in (("base_tool", "1.1.0"), ("top_tool", "1.0.0")):
        assert _repo.Row(_name) == _repo.Cell(_name, _version), f"dependent: README {_name}"
    assert _repo.Row("top_tool", "origin/HUB^1") == "-", "dependent: one tool in each commit"

    # step : 허용 버전 불일치 - 함께 요청할 도구를 알림
    _repo.Tool("base_tool", "2.0.0")
    _code, _out = _repo.Test("base_tool")
    assert _code == 1 and "request top_tool together" in _out, f"range: {_out}"

    # step : 의존하는 도구를 함께 테스트하지 않은 결과 - 거절
    _repo.Tool("base_tool", "1.1.1")
    _code, _out = _repo.Test("base_tool")
    assert _code == 0 and "== test top_tool" in _out, f"together: {_out}"
    assert _repo.Results()["top_tool"]["commit"] == _repo.Git(
        "rev-parse", "origin/top_tool"), "together: commit of the tool in HUB"
    _file = _repo.work / ".utils/test_results.toml"
    _good = _file.read_text(encoding="utf-8")
    _file.write_text(_good.replace('base_tool = "1.1.1"', 'base_tool = "1.1.0"'), encoding="utf-8")
    _code, _out = _repo.Submit("base_tool")
    assert _code == 1 and "top_tool: not tested with" in _out, f"together: {_out}"
    _file.write_text(_good, encoding="utf-8")
    _code, _out = _repo.Submit("base_tool")
    assert _code == 0 and _repo.Version("base_tool") == "1.1.1", f"together: {_out}"
