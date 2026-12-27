"""노드의 흐름 - 선언, build, dict 변환, 파일 round-trip, `Payload_Node` 입출력

자원 파일 없음
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any

import pytest

from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.node.base import Base_Node
from python_toolbox.runtime.node.data import Payload_Node


class _Kind(Enum):
    A = 1


class _Bad_enum(Base_Node):
    kind: _Kind = _Kind.A


class _Bad_key(Base_Node):
    table: dict[int, str] = field(default_factory=dict)


class _Size(Base_Node):
    width: int


class _Sizes(Base_Node):
    sizes: list[_Size] = field(default_factory=list)


class _Point(Base_Node):
    x: float = 0.0
    y: float = 0.0


class _Same_point(Base_Node):
    x: float = 0.0
    y: float = 0.0


class _Plan(Base_Node):
    start: datetime
    day: date
    at: time | None = None
    files: dict[str, Path] = field(default_factory=dict)
    days: set[date] = field(default_factory=set)


class _Table(Payload_Node):
    count: int = 0


@dataclass
class _Limit(Base_Node):
    size: int = 1
    name: str = ""

    def __post_init__(self) -> None:
        if self.size <= 0:
            raise ValueError("size must be > 0")


class _Item(Base_Node):
    name: str = ""
    folder: Path | None = None
    tags: set[str] = field(default_factory=set)
    pair: tuple[int, float] = (0, 0.0)
    point: _Point = field(default_factory=_Point)
    points: dict[str, _Point] = field(default_factory=dict)
    steps: list[_Point] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)
    table: _Table = field(default_factory=_Table)


def test_node(tmp_path: Path) -> None:
    # step : declare - taken name, unsupported type fail
    with pytest.raises(TypeError, match="reserved"):
        type("_Bad", (Base_Node,), {"__annotations__": {"To_dict": "str"}})
    for _bad in (_Bad_enum, _Bad_key):
        with pytest.raises(TypeError, match="unsupported"):
            _bad()

    # step : required - field without a default must be given, also as a member
    assert _Size(width=3).width == 3, "required: given"
    with pytest.raises(TypeError, match="width"):
        _Size(**{})
    with pytest.raises(TypeError, match=r"sizes\[1\].*width"):
        _Sizes(**{"sizes": [{"width": 1}, {}]})

    # step : build - converted by the declared type, failure has the address
    _data: dict[str, Any] = {
        "name": "a", "point": {"x": 1}, "points": {"p": {"x": 2}},
        "steps": [{"x": 3}]
    }
    _item = _Item(**_data)
    assert type(_item.point.x) is float, "build: converted"
    assert _item.points["p"].x == 2, "build: node in a dict"
    assert _item.steps[0].x == 3, "build: node in a list"
    with pytest.raises(TypeError, match="points.p"):
        setattr(_item, "points", {"p": {"x": "no"}})
    with pytest.raises(TypeError, match="x: expected float, got bool"):
        _item.point.x = True
    with pytest.raises(ValueError, match="> 0"):
        _Limit(size=0)
    assert _Point(x=1) == _Point(x=1.0) and _Point() != _Same_point(), "build: equality"

    # step : fill - only the keys in the dict, member objects stay
    _point, _step = _item.point, _item.steps[0]
    _item.From_dict({"point": {"y": 5}, "steps": [{"x": 4}, {"x": 6}], "points": {"q": {"x": 7}}})
    assert _item.name == "a", "fill: other fields stay"
    assert _item.point is _point, "fill: member object stays"
    assert (_point.x, _point.y) == (1, 5), "fill: given keys only"
    assert _item.steps[0] is _step and [_s.x for _s in _item.steps] == [4, 6], "fill: list in order"
    assert list(_item.points) == ["q"], "fill: dict by key"
    with pytest.raises(TypeError, match=r"steps\[1\].*'z'"):
        _item.From_dict({"steps": [{}, {"z": 1}]})

    # step : condition - checked after filling too, the node keeps its values when it fails
    _limit = _Limit(size=3, name="a")
    with pytest.raises(ValueError, match="> 0"):
        _limit.From_dict({"name": "b", "size": 0})
    assert (_limit.size, _limit.name) == (3, "a"), "condition: unchanged after a failure"
    _limit.From_dict({"size": 5})
    assert _limit.size == 5, "condition: filled"

    # step : save and restore - same values through each format
    _item.folder, _item.tags, _item.pair = Path("raw/in"), {"b", "a"}, (1, 2)
    _dict = _item.To_dict()
    _got = (_dict["folder"], _dict["tags"], _dict["pair"])
    assert _got == ("raw/in", ["a", "b"], [1, 2]), f"dict: basic values {_got}"
    for _name in ("item.yaml", "item.json"):
        Write_to(tmp_path / _name, _item.To_dict()).Unwrap()
        _got = _Item()
        _got.From_dict(Read_from(tmp_path / _name).Unwrap())
        assert _got == _item, f"restore: {_name}"
    assert "folder: raw/in" in (tmp_path / "item.yaml").read_text(), "save: path as it is"

    # step : objects stored as a text - back to the declared type, also inside containers
    _kst = timezone(timedelta(hours=9))
    _plan = _Plan(
        start=datetime(2026, 1, 2, 3, 4, 5, 600, _kst), day=date(2026, 1, 2),
        at=time(3, 4), files={"a": Path("raw/a")}, days={date(2026, 1, 3), date(2026, 1, 2)}
    )
    _dict = _plan.To_dict()
    assert _dict["start"] == "2026-01-02T03:04:05.000600+09:00", f"text: {_dict}"
    assert (_dict["at"], _dict["days"]) == ("03:04:00", ["2026-01-02", "2026-01-03"]), f"text: {_dict}"
    for _name in ("plan.yaml", "plan.json"):
        Write_to(tmp_path / _name, _dict).Unwrap()
        assert _Plan(**Read_from(tmp_path / _name).Unwrap()) == _plan, f"text: back from {_name}"
    for _field, _value, _message in (
        ("start", "tomorrow", "start: cannot read 'tomorrow' as datetime"),
        ("day", datetime(2026, 1, 2, 3), "day: expected date, got datetime"),
        ("at", 3, "at: expected time, got int")
    ):
        with pytest.raises(TypeError, match=_message):
            setattr(_plan, _field, _value)

    # step : data - only the file name is in the dict, the folder is given when used
    _rows = [{"k": "1"}, {"k": "2"}]
    _item.table.count, _item.table.data = 2, _rows
    with pytest.raises(ValueError, match="no file name"):
        _item.table.Write(tmp_path / "one")
    _item.table.Write(tmp_path / "one", "rows.csv")
    _want = {"file": "rows.csv", "count": 2}
    assert _item.To_dict()["table"] == _want, "data: name and other fields"
    assert not _item.table.loaded, "data: emptied after writing"
    with pytest.raises(RuntimeError, match="not loaded"):
        _item.table.data
    with pytest.raises(RuntimeError, match="not loaded"):
        _item.table.Write(tmp_path / "one")

    # step : data - read when needed, written to another folder
    _got = _Item()
    _got.From_dict(_item.To_dict())
    assert not _got.table.loaded, "data: not loaded by filling"
    _got.table.Read(tmp_path / "one")
    assert _got.table.data == _rows, "data: read"
    _got.table.data.append({"k": "3"})
    _got.table.Write(tmp_path / "two")
    _got.table.Read(tmp_path / "two")
    assert len(_got.table.data) == 3, "data: written to the other folder"
    _first = Read_from(tmp_path / "one" / "rows.csv").data
    assert _first == _rows, "data: first folder unchanged"

    # step : data - failure keeps what is in memory and the name
    with pytest.raises(ValueError, match="unknown file extension"):
        _got.table.Write(tmp_path, "rows.zzz")
    with pytest.raises(FileNotFoundError):
        _got.table.Read(tmp_path / "none")
    assert _got.table.file == "rows.csv" and len(_got.table.data) == 3, "data: kept after a failure"

    # step : copy - independent members
    _copied = copy.deepcopy(_got)
    _copied.point.x = 9
    assert _got.point.x == 1 and _copied.table.data == _got.table.data, "copy"
