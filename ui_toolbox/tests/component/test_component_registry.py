"""`COMPONENTS` 의 흐름 - 이름으로 찾기, control 의 이름 규약, 소비처의 부품 추가

입력 파일 없음
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from ui_toolbox.builder._make import Find, Make
from ui_toolbox.component import COMPONENTS

#: `COMPONENTS` 에 있어야 하는 이름
_CONTROLS = ["Bool_Check", "Bool_Toggle", "Int_Spin", "Float_Spin", "Int_Slider", "Float_Slider", "Str_Text",
             "List_Text", "Path_Text", "Paths_Text", "Choice_Combo", "Choice_Radio", "Choices_Check", "Readout"]
_OTHERS = ["Table_View", "Tree_View", "Progress_Bar", "Raster_Editor", "Line", "Head", "Section"]


def test_registry_flow(monkeypatch: pytest.MonkeyPatch) -> None:
    # step : 찾기 - key 는 클래스 이름, 값은 위젯
    for _name in _CONTROLS + _OTHERS:
        _cls = COMPONENTS[_name]
        assert _cls.__name__ == _name, f"get: key {_name} vs class name {_cls.__name__}"
        assert issubclass(_cls, QWidget), f"get: {_name} is not a widget"

    # step : 이름 규약 - 모든 control 이 세 이름을 가짐
    for _name in _CONTROLS:
        for _attr in ("Value", "Set_value", "value_changed"):
            assert hasattr(COMPONENTS[_name], _attr), f"contract: {_name} has no {_attr}"

    # step : 소비처의 부품 - 이름으로 추가, 같은 이름은 교체
    class Pose_Edit(QWidget):
        pass

    class Pose_Edit_2(QWidget):
        pass

    monkeypatch.setitem(COMPONENTS, "Pose_Edit", Pose_Edit)
    assert Find("Pose_Edit") is Pose_Edit, "consumer: found by the given name"
    monkeypatch.setitem(COMPONENTS, "Pose_Edit", Pose_Edit_2)
    assert Find("Pose_Edit") is Pose_Edit_2, "consumer: the same name is replaced"

    # step : 실패 - 없는 이름, 소문자 이름, 위젯이 아닌 클래스의 생성
    for _name in ("Nothing", "table_view"):
        with pytest.raises(KeyError, match=_name):
            Find(_name)
    monkeypatch.setitem(COMPONENTS, "Plain", type("Plain", (), {}))
    with pytest.raises(TypeError, match="must be a widget"):
        Make(Find("Plain"), {}, "root.items.a", None)
