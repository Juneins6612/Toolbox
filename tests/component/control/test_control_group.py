"""control 묶음의 흐름 - 여러 control 을 `{key: 값}` 하나로 읽고 씀

입력 `tests/resource/component/control_group.yaml` : `form`(Control_Group) -
`max_deg`(Float_Spin), `overwrite`(Bool_Check), control 이 아닌 `note`(qt_QLabel)
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QWidget
from python_toolbox.runtime.meta.meta import Meta

from ui_toolbox.builder import Fill
from ui_toolbox.component.control._group import Control_Group
from ui_toolbox.component.popup import Popup

_RESOURCE = Path(__file__).parents[2] / "resource" / "component" / "control_group.yaml"


def test_control_group_flow():
    # step : 생성 - 자식마다 이름이 있는 행, 값에는 control 만
    _meta = Meta()
    _meta.Load(_RESOURCE)
    _root = Popup()
    Fill(_root, _meta.Get())
    _group = _root.items.Find("form")
    assert isinstance(_group, Control_Group), "build: group from config"
    assert _group.layout().itemAt(0).widget().text() == "UV 각도(deg)", "build: row label is the title"
    assert _group.Value() == {"max_deg": 30.0, "overwrite": False}, f"build: control values only {_group.Value()}"

    # step : 쓰기 - 받은 key 만 변경, 신호 없음
    _seen: list = []
    _group.value_changed.connect(_seen.append)
    _group.Set_value({"overwrite": True})
    assert _group.Value() == {"max_deg": 30.0, "overwrite": True} and _seen == [], "set: given keys, no signal"

    # step : 변경 - control 하나가 바뀌면 전체 값으로 신호 발생
    _root.items.Find("form.max_deg").setValue(45.0)
    assert _seen == [{"max_deg": 45.0, "overwrite": True}], f"change: whole value {_seen}"

    # step : 실패 - 없는 key, dict 가 아닌 값, 중복된 key
    with pytest.raises(KeyError):
        _group.Set_value({"ghost": 1})
    with pytest.raises(TypeError):
        _group.Set_value([1])
    with pytest.raises(KeyError):
        _group.Add("max_deg", QWidget())
