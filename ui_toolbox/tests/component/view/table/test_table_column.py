"""table 의 열 선언의 흐름 - 선언과 값의 검사, 표시할 문자열, 정렬 key

입력 파일 없음
"""

from __future__ import annotations

import pytest

from ui_toolbox.component.view.table._column import Blank, Check_columns, Check_value, Order, Text


def test_table_column_flow():
    # step : 선언의 검사 - 빠진 선택 key 를 채운 사본
    _cols = Check_columns([{"name": "k", "type": "str", "width": 3}, {"name": "n", "type": "float"}])
    assert _cols[0] == {"name": "k", "type": "str", "editable": False, "width": 3, "format": None}, \
        "check: optional keys filled"
    assert _cols[1]["editable"] is False and _cols[1]["width"] is None, "check: defaults False, None"
    assert Check_columns([{"name": "n", "type": "int", "width": "content"}])[0]["width"] == "content", \
        "check: width content"

    # step : 실패 - 잘못된 key, 이름, `type`, `width`, `format`, 편집을 허용한 `color`
    for _bad in ([{"name": "a"}], [{"name": "a", "type": "str", "size": 3}], [{"name": "a", "type": "str", "open": "x"}],
                 [{"name": "a", "type": "str"}, {"name": "a", "type": "int"}], [{"name": "a", "type": "list"}],
                 [{"name": "a", "type": "bool", "format": ","}], [{"name": "a", "type": "str", "format": ".1%"}],
                 [{"name": "a", "type": "color", "editable": True}]):
        with pytest.raises(ValueError):
            Check_columns(_bad)
    for _bad in ([{"name": "a", "type": "str", "editable": 1}],
                 [{"name": "a", "type": "str", "width": 0}], [{"name": "a", "type": "str", "width": 1.5}],
                 [{"name": "a", "type": "str", "width": True}], [{"name": "a", "type": "str", "width": "wide"}],
                 [{"name": "a", "type": "int", "format": 3}]):
        with pytest.raises(TypeError):
            Check_columns(_bad)

    # step : 값의 검사 - 같은 자료형, `float` 열의 int, None
    _int, _float = Check_columns([{"name": "i", "type": "int"}, {"name": "f", "type": "float"}])
    for _col, _v in ((_int, 3), (_int, None), (_float, 1.5), (_float, 1)):
        Check_value(_col, _v)

    # step : 실패 - 다른 자료형, bool 은 숫자가 아님
    for _col, _v in ((_int, True), (_int, 3.0), (_int, "3"), (_float, True), (_float, "1")):
        with pytest.raises(TypeError):
            Check_value(_col, _v)

    # step : `color` 의 값 - 0 ~ 1 의 숫자 셋인 tuple
    (_color,) = Check_columns([{"name": "c", "type": "color"}])
    Check_value(_color, (0, 0.5, 1.0))

    # step : 실패 - 숫자의 tuple 이 아님, 개수가 다름, 범위 밖
    for _v in ([0, 0, 0], (0, 0, True), "red"):
        with pytest.raises(TypeError):
            Check_value(_color, _v)
    for _v in ((0, 0), (0, 0, 1.5)):
        with pytest.raises(ValueError):
            Check_value(_color, _v)

    # step : 표시할 문자열 - `format` 적용, `color` 는 빈 문자열, `type` 의 기본값
    assert Text(_float, None) == "" and Text(_float, 1.5) == "1.5", "display text"
    _ratio, _count = Check_columns([{"name": "r", "type": "float", "format": ".1%"},
                                    {"name": "n", "type": "int", "format": ","}])
    assert Text(_ratio, 0.4567) == "45.7%" and Text(_count, 12345) == "12,345", "display text: format"
    assert Text(_color, (1, 0, 0)) == "", "display text: color has none"
    _types = ("bool", "int", "float", "str", "color")
    assert [Blank(_c) for _c in Check_columns([{"name": t, "type": t} for t in _types])] == [False, 0, 0.0, "", ()], \
        "blank values"

    # step : 정렬 - None 은 뒤
    assert sorted([2.5, None, 1, 0.5], key=lambda v: Order(_float, v)) == [0.5, 1, 2.5, None], "order: numbers, None last"
