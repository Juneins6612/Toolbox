"""파일 입출력의 흐름 - 형식별 round-trip, 실패의 종료 상태, 임시 파일 정리

자원 파일 없음
"""
from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from python_toolbox.file import (
    FILE_PROCESS,
    Csv_Option,
    File_Failure,
    File_Option,
    File_Process,
    Json_Option,
    Read_from,
    Unstorable,
    Write_to,
)
from python_toolbox.runtime_status import Runtime_Status


class _Rate(float):
    """`float` 를 상속한 타입 - numpy 의 `float64` 와 같은 경우"""


class _Raw(File_Process):
    """확장자가 `.raw` 가 아니면 쓰기를 거부하는 형식"""

    @classmethod
    def Check(cls, value: Any, at: str = "") -> None:
        if not isinstance(value, str):
            raise Unstorable(f"cannot store {type(value).__name__}")

    @classmethod
    def _Read(cls, file: Path, option: File_Option) -> str:
        return file.read_text(option.enc)

    @classmethod
    def _Write(cls, file: Path, data: str, option: File_Option) -> None:
        if file.suffix != ".raw":
            raise RuntimeError(f"unknown format: {file.name}")
        file.write_text(data, option.enc)


def test_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture
) -> None:
    # step : write and read back each format - OK, no tmp left
    _cases = {
        "a.json": {"name": "x", "items": [1, 2]},
        "a.yaml": {"name": "x", "items": [1, 2]},
        "a.csv": [{"k": "1", "v": "a"}, {"k": "2", "v": "b"}]
    }
    for _name, _data in _cases.items():
        _path = tmp_path / "sub" / _name
        assert Write_to(_path, _data).status is Runtime_Status.OK, f"round trip: write {_name}"
        _got = Read_from(_path)
        assert _got.status is Runtime_Status.OK, f"round trip: read {_name} -> {_got}"
        assert _got.data == _data, f"round trip: same data {_name} -> {_got.data}"
    assert not list(tmp_path.rglob("*.tmp*")), "round trip: no tmp left"

    # step : result is one object - cannot be taken apart like a tuple
    _result: Any = Read_from(tmp_path / "sub" / "a.json")
    with pytest.raises(TypeError):
        _ok, _data = _result

    # step : missing file -> NOT_FOUND, no data
    _got = Read_from(tmp_path / "none.yaml")
    assert _got.status is File_Failure.NOT_FOUND, f"missing: {_got}"
    assert _got.data is None, "missing: no data"

    # step : broken content -> PARSE, reason has the position
    _bad = tmp_path / "bad.json"
    _bad.write_text("{x", encoding="UTF-8")
    _got = Read_from(_bad)
    assert _got.status is File_Failure.PARSE, f"parse: {_got}"
    assert "line 1" in _got.reason, f"parse: position in the reason {_got.reason}"

    # step : value the format cannot hold -> UNSERIALIZABLE, old file kept, no tmp
    _keep = tmp_path / "sub" / "a.json"
    _got = Write_to(_keep, {"x": object()})
    assert _got.status is File_Failure.UNSERIALIZABLE, f"unserializable: {_got}"
    assert Read_from(_keep).data == _cases["a.json"], "unserializable: old file kept"
    assert not list(tmp_path.rglob("*.tmp*")), "unserializable: tmp removed"

    # step : one rule for every format - refused when written, with the place
    for _name, _data, _at in (
        ("b.json", {"a": [1, object()]}, "a[1]"), ("b.yaml", {"a": {"b": object()}}, "a.b"),
        ("b.csv", [{"a": object()}], "[0].a"), ("b.csv", {"a": 1}, "list of rows"),
        ("b.csv", ["x"], "[0]"), ("b.csv", [{"a": [1]}], "[0].a"),
        ("b.json", {"a": {1: "b"}}, "a: key 1"), ("b.yaml", {1: "a"}, "key 1")
    ):
        _got = Write_to(tmp_path / _name, _data)
        assert _got.status is File_Failure.UNSERIALIZABLE, f"refused: {_name} {_data} {_got}"
        assert _at in _got.reason, f"refused: place {_got.reason}"
        assert not (tmp_path / _name).exists(), "refused: no file"

    # step : only basic values - other types are the node's work
    for _value in (Path("a"), (1, 2), {1}, date(2026, 1, 2), File_Failure.IO, _Rate(0.5)):
        for _name, _data in (
            ("c.json", {"a": _value}), ("c.yaml", {"a": _value}), ("c.csv", [{"a": _value}])
        ):
            _got = Write_to(tmp_path / _name, _data)
            assert _got.status is File_Failure.UNSERIALIZABLE, f"basic: {_name} {_got}"
            assert f"cannot store {type(_value).__name__}" in _got.reason, f"basic: {_got.reason}"

    # step : a text like a date is a text
    (tmp_path / "d.yaml").write_text("day: 2026-01-02\nat: 2026-01-02T03:04:05\nn: 3\n")
    _want = {"day": "2026-01-02", "at": "2026-01-02T03:04:05", "n": 3}
    assert Read_from(tmp_path / "d.yaml").data == _want, "date: read as a text"
    for _name in ("e.yaml", "e.json"):
        Write_to(tmp_path / _name, _want).Unwrap()
        assert Read_from(tmp_path / _name).data == _want, f"date: back from {_name}"

    # step : read values follow the same rule
    for _name, _text, _at in (
        ("f.yaml", "a: {1: x}\n", "a: key 1"), ("f.yaml", "a: !!set {x}\n", "a: cannot store set"),
        ("f.csv", "a,b\n1,2,3\n", "[0]")
    ):
        (tmp_path / _name).write_text(_text)
        _got = Read_from(tmp_path / _name)
        assert _got.status is File_Failure.PARSE and _at in _got.reason, f"read: {_got}"

    # step : no write permission -> PERMISSION
    if sys.platform == "win32" or os.geteuid() != 0:  # root 는 권한 검사 대상이 아님
        _locked = tmp_path / "locked"
        _file = _locked / "a.yaml"
        Write_to(_file, {"a": 0}).Unwrap()
        # Windows 는 읽기 전용 파일이, 나머지는 읽기 전용 폴더가 쓰기를 막음
        _file.chmod(0o400)
        _locked.chmod(0o500)
        try:
            _got = Write_to(_file, {"a": 1})
            assert _got.status is File_Failure.PERMISSION, f"permission: {_got}"
            assert Read_from(_file).data == {"a": 0}, "permission: old file kept"
        finally:
            _locked.chmod(0o700)
            _file.chmod(0o600)

    # step : exception outside the table is raised, tmp removed
    monkeypatch.setitem(FILE_PROCESS, ".odd", _Raw)
    with pytest.raises(RuntimeError, match="unknown format"):
        Write_to(tmp_path / "rows.odd", "x")
    assert not (tmp_path / "rows.tmp.odd").exists(), "raised: tmp removed"
    assert not (tmp_path / "rows.odd").exists(), "raised: no file written"

    # step : .yml is the same format as .yaml
    Write_to(tmp_path / "a.yml", {"a": [1, 2]}).Unwrap()
    Write_to(tmp_path / "same.yaml", {"a": [1, 2]}).Unwrap()
    assert (tmp_path / "a.yml").read_text() == (tmp_path / "same.yaml").read_text(), "yml: same"
    assert Read_from(tmp_path / "a.yml").Unwrap() == {"a": [1, 2]}, "yml: read"

    # step : unknown extension -> UNKNOWN_FORMAT, like the other failures
    caplog.clear()
    for _got in (Read_from(tmp_path / "a.bin"), Write_to(tmp_path / "a.bin", {"a": 1})):
        assert _got.status is File_Failure.UNKNOWN_FORMAT, f"unknown: {_got}"
        assert "unknown file extension '.bin'" in _got.reason, f"unknown: {_got.reason}"
        with pytest.raises(ValueError, match="unknown file extension"):
            _got.Unwrap()
    assert not (tmp_path / "a.bin").exists(), "unknown: nothing written"
    assert [_r.levelname for _r in caplog.records] == ["WARNING"] * 2, "unknown: in the log"

    # step : format added from outside - the tmp file keeps the extension
    monkeypatch.setitem(FILE_PROCESS, ".raw", _Raw)
    assert Write_to(tmp_path / "a.raw", "x").status is Runtime_Status.OK, "added: write"
    assert Read_from(tmp_path / "a.raw").data == "x", "added: read"
    assert Write_to(tmp_path / "a.raw", 1).status is File_Failure.UNSERIALIZABLE, "added: refused"
    assert not list(tmp_path.rglob("*.tmp*")), "added: no tmp left"

    # step : a text works as a path
    _text = str(tmp_path / "text.json")
    Write_to(_text, {"a": 1}).Unwrap()
    assert Read_from(_text).Unwrap() == {"a": 1}, "text path"

    # step : settings go in one object, apart from the data
    _rows = [{"a": "1", "b": "2"}]
    _option = Csv_Option(delimiter=";", fieldnames=["b", "a"])
    Write_to(tmp_path / "o.csv", _rows, _option).Unwrap()
    assert (tmp_path / "o.csv").read_text().splitlines() == ["b;a", "2;1"], "option: used"
    assert Read_from(tmp_path / "o.csv", _option).Unwrap() == _rows, "option: read back"
    Write_to(tmp_path / "o.json", {"a": "가"}, Json_Option(enc="cp949", indent=1)).Unwrap()
    assert (tmp_path / "o.json").read_bytes() == '{\n "a": "가"\n}'.encode("cp949"), "option: enc"
    with pytest.raises(TypeError, match="indnt"):
        Json_Option(indnt=2)  # type: ignore[call-arg]
    for _call in (
        lambda: Write_to(tmp_path / "p.json", {}, Csv_Option()),
        lambda: Read_from(tmp_path / "o.json", Csv_Option())
    ):
        with pytest.raises(TypeError, match="expected Json_Option, got Csv_Option"):
            _call()
    assert not (tmp_path / "p.json").exists(), "option: refused before writing"

    # step : text about another file stays a text
    (tmp_path / "top.yaml").write_text("model: file@./none.yaml\n")
    _got = Read_from(tmp_path / "top.yaml")
    assert _got.data == {"model": "file@./none.yaml"}, "one file: not followed"

    # step : result as a value or an exception
    assert Read_from(_keep).Unwrap() == _cases["a.json"], "unwrap: value"
    for _name, _error in (("none.yaml", FileNotFoundError), ("bad.json", ValueError)):
        with pytest.raises(_error, match=_name):
            Read_from(tmp_path / _name).Unwrap()
