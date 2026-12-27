"""control 의 이름 규약 `Value`, `Set_value`, `value_changed` 의 흐름 - 모든 control 이 같음

- 사용자가 바꾸면 `value_changed` 한 번, `Set_value` 는 신호 없음
- `Readout` 은 사용자가 바꿀 수 없어 신호 없음

입력 파일 없음
"""

from __future__ import annotations

from unittest import mock

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog
from PySide6.QtTest import QTest

from ui_toolbox.component.control._bool import Bool_Check, Bool_Toggle
from ui_toolbox.component.control._choice import Choice_Combo, Choice_Radio, Choices_Check
from ui_toolbox.component.control._number import Float_Slider, Float_Spin, Int_Slider, Int_Spin
from ui_toolbox.component.control._readout import Readout
from ui_toolbox.component.control._text import List_Text, Path_Text, Paths_Text, Str_Text


def _human(control, act, want, name: str) -> None:
    """사용자의 조작과 `Set_value` 를 차례로 확인

    Args:
        act: 사용자의 조작을 흉내 내는 함수
        want: 조작한 뒤의 값
    """
    _got: list = []
    control.value_changed.connect(_got.append)
    act(control)
    assert _got == [want], f"{name}: human edit -> value_changed {_got}"
    assert control.Value() == want, f"{name} : Value() {control.Value()!r}"
    _got.clear()
    control.Set_value(want)
    assert _got == [], f"{name}: Set_value is silent"
    assert control.Value() == want, f"{name}: Value() after Set_value"


def test_contract_flow():
    # step : 이름 규약 - 모든 control 이 세 이름을 가짐
    _all = [Bool_Check(), Bool_Toggle("t"), Int_Spin(0, 10, 3), Float_Spin(0, 1, 0.5), Int_Slider(0, 100, 10),
            Float_Slider(0, 1, 0.5), Str_Text("a"), List_Text(["a"]), Path_Text(), Paths_Text(),
            Choice_Combo([1, 2], default=1), Choice_Radio(["x", "y"], default="x"), Choices_Check(["x", "y"])]
    for _c in _all:
        for _name in ("Value", "Set_value", "value_changed"):
            assert hasattr(_c, _name), f"contract: {type(_c).__name__} has no {_name}"

    # step : bool
    _human(Bool_Check(), lambda c: c.click(), True, "Bool_Check")
    _human(Bool_Toggle("t"), lambda c: c.click(), True, "Bool_Toggle")

    # step : 숫자
    _human(Int_Spin(0, 10, 3), lambda c: c.stepBy(1), 4, "Int_Spin")
    _human(Float_Spin(0, 1, 0.5, step=0.1), lambda c: c.stepBy(1), 0.6, "Float_Spin")
    _human(Int_Slider(0, 100, 10, step=5), lambda c: c._slider.setValue(4), 20, "Int_Slider")
    _human(Float_Slider(0, 1, 0.5, step=0.1), lambda c: c._spin.stepBy(1), 0.6, "Float_Slider")

    # step : 문자열
    _human(Str_Text("a"), lambda c: (QTest.keyClicks(c, "b"), QTest.keyClick(c, Qt.Key.Key_Return)), "ab", "Str_Text")
    _human(List_Text(None), lambda c: (QTest.keyClicks(c, "a, b"), QTest.keyClick(c, Qt.Key.Key_Return)),
           ["a", "b"], "List_Text")
    with mock.patch.object(QFileDialog, "getExistingDirectory", return_value="/etc"):
        _human(Path_Text(), lambda c: c._browse(), "/etc", "Path_Text")
    with mock.patch.object(QFileDialog, "getOpenFileNames", return_value=(["/a/1.png", "/a/2.png"], "")):
        _human(Paths_Text(), lambda c: c._browse(), ["/a/1.png", "/a/2.png"], "Paths_Text")

    # step : 선택
    _human(Choice_Combo([1, 2, 3], default=1), lambda c: c.setCurrentIndex(2), 3, "Choice_Combo")
    _human(Choice_Radio(["x", "y"], default="x"), lambda c: c._group.button(1).click(), "y", "Choice_Radio")
    _human(Choices_Check(["x", "y", "z"]), lambda c: c._group.button(2).click(), ["z"], "Choices_Check")

    # step : `Readout` - 신호 없음, 값은 받은 그대로
    _r = Readout([1, 2])
    _got: list = []
    _r.value_changed.connect(_got.append)
    _r.Set_value({"k": 1})
    assert _got == [] and _r.Value() == {"k": 1}, "Readout: value kept, silent"
    assert Readout([1, 2]).text() == "1, 2" and Readout(None).text() == "", "Readout: list joined by comma, None empty"
    assert Readout(3, display=lambda v: f"<{v}>").text() == "<3>", "Readout : display"
