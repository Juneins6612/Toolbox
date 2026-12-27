"""table 의 model 의 흐름 - 행의 교체와 추가, 정렬, 필터, 편집, 표시 형식

입력 파일 없음
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPersistentModelIndex, Qt

from ui_toolbox.component.view.table._model import Pattern, Table_Model

_COLS = [{"name": "k", "type": "str"},
         {"name": "n", "type": "float", "editable": True},
         {"name": "on", "type": "bool", "editable": True}]


def _shown(m: Table_Model) -> list[str]:
    """행마다의 `k` - 표시된 순서"""
    return [m.Row(m.Source(_i))["k"] for _i in range(m.rowCount())]


def test_table_model_flow():
    # step : 행의 교체 - 원본 순서, 선언에 없는 key 도 보관
    _m = Table_Model(_COLS)
    _m.Set_rows([{"k": "b", "n": 2.0, "on": True, "extra": 1}, {"k": "a", "n": None}, {"k": "c", "n": 1}])
    assert _shown(_m) == ["b", "a", "c"] and _m.Row(0)["extra"] == 1, "set: source order, keeps undeclared keys"

    # step : 실패 - 열의 `type` 과 맞지 않는 값, 기존 행은 그대로
    with pytest.raises(TypeError):
        _m.Set_rows([{"k": 3}])
    assert _shown(_m) == ["b", "a", "c"], "set failure: previous rows kept"

    # step : 정렬 - 오름차순, 내림차순, 없음, None 은 항상 뒤
    _m.Cycle(1)
    assert _shown(_m) == ["c", "b", "a"] and _m.headerData(1, Qt.Orientation.Horizontal) == "n ▲", "sort: ascending"
    _m.Cycle(1)
    assert _shown(_m) == ["b", "c", "a"], "sort: descending - None last"
    _m.Cycle(1)
    assert _shown(_m) == ["b", "a", "c"] and _m.headerData(1, Qt.Orientation.Horizontal) == "n", "sort: none"

    # step : 여러 열의 정렬 - 다른 열의 정렬을 유지하며 추가, 헤더에 우선순위
    _m.Set_rows([{"k": "b", "n": 1.0}, {"k": "a", "n": 1.0}, {"k": "c", "n": 0.0}])
    _m.Cycle(1)
    _m.Cycle(0, keep=True)
    assert _shown(_m) == ["c", "a", "b"], "chain: n then k"
    assert _m.headerData(0, Qt.Orientation.Horizontal) == "k ▲2", "chain: rank shown"
    _m.sort(-1)

    # step : 행의 추가 - 정렬된 위치에 표시
    _m.Cycle(1)
    _m.Extend([{"k": "d", "n": 0.5}])
    assert _shown(_m) == ["c", "d", "b", "a"], "extend: sorted position"
    _m.sort(-1)

    # step : 필터 - 부분 일치, 대소문자 무시, `*` 와 `?`, 정규식 문자는 문자 그대로
    _m.Filter("D")
    assert _shown(_m) == ["d"], "filter: case-insensitive"
    _m.Filter("0.?")
    assert set(_shown(_m)) == {"c", "d"}, "filter: ? is one char"
    _m.Filter("")
    assert Pattern("a.c").search("abc") is None, "filter: regex chars are literal"

    # step : 편집 - 열의 `type` 으로 변환, 값의 검사, bool 은 체크박스
    _i = _m.index(_m.Shown(3), 1)
    assert _m.data(_i, Qt.ItemDataRole.EditRole) == 0.5, "edit: value"
    assert _m.setData(_i, 9.0) and _m.Row(3)["n"] == 9.0, "edit: changed"
    with pytest.raises(TypeError):
        _m.setData(_i, "x")
    _m.Set_rows([{"k": "a", "n": 1, "on": False}, {"k": "b", "n": None, "on": None}])
    assert _m.data(_m.index(0, 1), Qt.ItemDataRole.EditRole) == 1.0, "edit: int in a float column becomes float"
    _check = _m.index(0, 2)
    assert _m.flags(_check) & Qt.ItemFlag.ItemIsUserCheckable, "check: editable column"
    assert _m.setData(_check, Qt.CheckState.Checked.value, Qt.ItemDataRole.CheckStateRole) and _m.Row(0)["on"] is True, \
        "check: changed"
    assert not _m.flags(_m.index(1, 2)) & Qt.ItemFlag.ItemIsUserCheckable, "check: none for None"
    assert not _m.flags(_m.index(0, 0)) & Qt.ItemFlag.ItemIsEditable, "edit: off by default"

    # step : 편집 신호 - 바뀐 값마다 한 번, 같은 값은 신호 없음
    _edits: list = []
    _m.edited.connect(lambda at, name, value: _edits.append((at, name, value)))
    _m.setData(_m.index(0, 1), 3.0)
    _m.setData(_m.index(0, 1), 3.0)
    assert _edits == [(0, "n", 3.0)], "edited: source row, name, value once"

    # step : CSV 의 행 - 열 이름, 표시되는 문자열
    assert _m.Titles() == ["k", "n", "on"] and _m.Line(1) == ["b", "", ""], "CSV line"

    # step : 일부 행의 교체 - 정렬된 위치로 이동, 선택은 원본 행을 따라감
    _m.Set_rows([{"k": "a", "n": 1.0}, {"k": "b", "n": 2.0}, {"k": "c", "n": 3.0}])
    _m.Cycle(1)
    _held = QPersistentModelIndex(_m.index(_m.Shown(0), 0))
    _m.Update_rows({0: {"k": "a", "n": 9.0}})
    assert _shown(_m) == ["b", "c", "a"], "update: sorted position"
    assert _m.Source(_held.row()) == 0, "update: held index follows the source row"

    # step : 실패 - 하나라도 잘못되면 모두 그대로, 없는 행 번호
    with pytest.raises(TypeError):
        _m.Update_rows({1: {"k": "b", "n": 5.0}, 2: {"k": 3}})
    assert _m.Row(1)["n"] == 2.0, "update failure: nothing changed"
    with pytest.raises(IndexError):
        _m.Update_rows({7: {"k": "x"}})

    # step : 표시 형식 - `color` 는 배경색만, 숫자는 오른쪽 정렬
    _c = Table_Model([{"name": "c", "type": "color"}, {"name": "n", "type": "int"}])
    _c.Set_rows([{"c": (1.0, 0.0, 0.0), "n": 1}])
    assert _c.data(_c.index(0, 0), Qt.ItemDataRole.BackgroundRole).red() == 255, "color: background"
    assert _c.data(_c.index(0, 0)) is None, "color: no text"
    assert _c.data(_c.index(0, 1), Qt.ItemDataRole.TextAlignmentRole) & Qt.AlignmentFlag.AlignRight, "number: right"
