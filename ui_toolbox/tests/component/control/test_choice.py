"""후보에서 고르는 control 의 흐름 - 기본값, None 으로 되돌리기, 배치 방향

입력 파일 없음
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QBoxLayout

from ui_toolbox.component.control._choice import Choice_Combo, Choice_Radio, Choices_Check


def test_choice_flow():
    # step : 기본값 - 값으로 지정, 번호로 지정
    assert Choice_Combo([1, 2, 3], default=2).Value() == 2, "default: value"
    assert Choice_Radio(["x", "y", "z"], default_at=2).Value() == "z", "default: index"
    assert Choices_Check(["x", "y"]).Value() == [], "default: multi picks nothing when unset"
    assert Choices_Check(["x", "y", "z"], default_at=[2, 0]).Value() == ["x", "z"], "default: multi in option order"

    # step : 실패 - 기본값이 없음, 둘 다 지정, 범위 밖의 번호
    for _make in (lambda: Choice_Radio(["x"]), lambda: Choice_Radio(["x"], default="x", default_at=0),
                  lambda: Choice_Combo([1], default_at=5), lambda: Choices_Check(["x"], default=["x"], default_at=[0])):
        with pytest.raises(ValueError):
            _make()

    # step : None - 기본값으로 변경
    _c = Choice_Combo([1, 2, 3], default=2)
    _c.Set_value(3)
    _c.Set_value(None)
    assert _c.Value() == 2, "None: single back to default"
    _k = Choices_Check(["x", "y"], default_at=[1])
    _k.Set_value(["x"])
    _k.Set_value(None)
    assert _k.Value() == ["y"], "None: multi back to default"

    # step : 실패 - 후보에 없는 값
    with pytest.raises(ValueError):
        _c.Set_value(9)
    with pytest.raises(ValueError):
        _k.Set_value(["q"])

    # step : 배치 방향 - 기본은 가로, `vertical` 이면 세로
    _h = Choice_Radio(["x", "y"], default="x")
    _v = Choices_Check(["x", "y"], vertical=True)
    assert _h.layout().direction() == QBoxLayout.Direction.LeftToRight, "direction: horizontal by default"
    assert _v.layout().direction() == QBoxLayout.Direction.TopToBottom, "direction: vertical"

    # step : 실패 - bool 이 아닌 `vertical`
    for _bad in ("vertical", None, 1):
        with pytest.raises(TypeError):
            Choice_Radio(["x"], default="x", vertical=_bad)
