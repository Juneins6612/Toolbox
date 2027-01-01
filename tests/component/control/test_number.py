"""숫자 control 의 흐름 - 빈 값, 슬라이더와 스핀박스의 연동, snap

입력 파일 없음
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from ui_toolbox.component.control._number import Float_Slider, Float_Spin, Int_Slider, Int_Spin


def _type(spin: Int_Spin | Float_Spin, text: str) -> None:
    """입력을 모두 지우고 `text` 를 입력한 뒤 Enter"""
    spin.show()
    _line = spin.lineEdit()
    _line.selectAll()
    QTest.keyClick(_line, Qt.Key.Key_Delete)
    QTest.keyClicks(_line, text)
    QTest.keyClick(_line, Qt.Key.Key_Return)


def test_number_flow():
    # step : 빈 값을 허용하지 않음 - None 은 실패
    _plain = Int_Spin(0, 10, 3)
    assert _plain.minimum() == 0, "empty off: minimum unchanged"
    with pytest.raises(ValueError):
        _plain.Set_value(None)
    with pytest.raises(ValueError):
        Int_Spin(0, 10, None)

    # step : 실패 - 빈 문자열인 `empty`, Qt 는 지정하지 않은 것으로 처리
    with pytest.raises(ValueError):
        Int_Spin(0, 10, 3, empty="")

    # step : 빈 값을 허용 - 하한보다 한 단계 아래의 숫자, `empty` 를 표시
    _f = Float_Spin(0.0, 1.0, None, step=0.1, empty="auto")
    assert _f.Value() is None and _f.text() == "auto", "empty: starts None, text shown"
    assert _f.minimum() == pytest.approx(-0.1), "empty: sentinel one step below minimum"
    _f.Set_value(0.4)
    assert _f.Value() == pytest.approx(0.4), "empty: set value"
    _f.Set_value(None)
    assert _f.Value() is None, "empty: set None"

    # step : 입력을 모두 지우면 빈 값, 다시 입력하면 그 값
    for _spin in (Int_Spin(0, 10, 5, empty="auto"), Float_Spin(0, 10, 5, empty="auto")):
        _name = type(_spin).__name__
        _got: list = []
        _spin.value_changed.connect(_got.append)
        _type(_spin, "")
        assert _spin.Value() is None and _got and _got[-1] is None, f"clear: {_name} empty, value_changed(None)"
        _type(_spin, "3")
        assert _spin.Value() == 3 and _got[-1] == 3, f"clear: {_name} typed again {_got}"

    # step : 빈 값을 허용하지 않으면 지워도 앞의 값
    for _spin in (Int_Spin(0, 10, 5), Float_Spin(0, 10, 5)):
        _type(_spin, "")
        assert _spin.Value() == 5, f"clear: {type(_spin).__name__} keeps the value"

    # step : 슬라이더 - 스핀박스의 값을 따라감, 빈 값이면 하한에서 `empty` 속성
    _s = Float_Slider(0.0, 1.0, 0.5, step=0.1, empty="auto")
    assert _s._slider.value() == 5, "slider: initial position"
    _s.Set_value(None)
    assert _s.Value() is None and _s._slider.value() == 0, "slider: empty at minimum"
    assert _s._slider.property("empty") is True, "slider: empty property"
    _s.Set_value(0.8)
    assert _s._slider.value() == 8 and _s._slider.property("empty") is False, "slider: follows a value"

    # step : 빈 값인 슬라이더 - 누르면 그 위치의 값
    _s.Set_value(None)
    _got = []
    _s.value_changed.connect(_got.append)
    _s._slider.sliderPressed.emit()
    assert _s.Value() == pytest.approx(0.0) and _got, "slider: press on empty gives minimum"

    # step : snap - 신호는 맞춰진 값으로 한 번
    _n = Int_Slider(0, 100, 10, step=5, snaps=[50])
    _got = []
    _n.value_changed.connect(_got.append)
    _n._slider.setValue(9)
    assert _got == [50] and _n.Value() == 50, f"snap: {_got}"
