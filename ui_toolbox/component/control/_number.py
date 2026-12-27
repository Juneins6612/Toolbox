"""숫자를 읽고 쓰는 control - 스핀박스, 슬라이더를 더한 스핀박스

빈 값(None)은 `empty` 에 문자열을 줄 때만 허용
- 하한보다 한 단계 아래의 숫자가 빈 값 - 스핀박스는 `empty` 를 표시
- 입력을 모두 지워도 빈 값
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPen, QValidator
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QSlider,
    QSpinBox,
    QStyle,
    QStyleOptionSlider,
    QWidget,
)

#: 빈 값일 때 켜지는 슬라이더의 Qt 속성 - style 의 `QSlider[empty="true"]`
_EMPTY = "empty"


# ── 스핀박스 ──────────────────────────────────────────────────────────────────
def _range(spin: QAbstractSpinBox, min: float, max: float, step: float,
           empty: str | None) -> None:
    """범위, 단위, 빈 값의 표시를 설정

    Raises:
        ValueError: 빈 문자열인 `empty` - Qt 는 표시할 것이 없다고 보고 숫자를 표시
    """
    if empty is not None and not empty:
        raise ValueError("empty must be non-empty text - an empty string shows the sentinel as a number")
    spin.setRange(min if empty is None else min - step, max)
    spin.setSingleStep(step)
    if empty is not None:
        spin.setSpecialValueText(empty)


def _read(spin: QAbstractSpinBox, raw: float, empty: str | None) -> Any:
    """Qt 의 값 -> control 의 값 - 빈 값이면 None"""
    return None if empty is not None and raw == spin.minimum() else raw


def _write(spin: QAbstractSpinBox, value: Any, empty: str | None, cast: type) -> None:
    """control 의 값 -> Qt 의 값 - 신호 없음

    Raises:
        ValueError: `empty` 가 없는 control 의 None
    """
    if value is None and empty is None:
        raise ValueError(f"{type(spin).__name__}: None needs `empty` set")
    spin.blockSignals(True)
    spin.setValue(spin.minimum() if value is None else cast(value))
    spin.blockSignals(False)


def _blank(text: str, empty: str | None) -> bool:
    """빈 값을 허용하고 입력이 모두 지워졌는지"""
    return empty is not None and not text.strip()


class Int_Spin(QSpinBox):
    """정수 하나 - 스핀박스

    Attributes:
        value_changed: 바뀐 값 또는 None
    """

    value_changed = Signal(object)

    def __init__(self, min: int, max: int, default: int | None, step: int = 1,
                 empty: str | None = None, parent: QWidget | None = None) -> None:
        """
        Args:
            min: 하한
            max: 상한
            default: 초기값 - None 은 `empty` 가 있을 때만
            step: 증감 단위
            empty: 빈 값의 표시 - 없으면 빈 값 금지
        """
        super().__init__(parent)
        self._empty = empty
        _range(self, min, max, step, empty)
        self.Set_value(default)
        self.valueChanged.connect(self._on_changed)

    def _on_changed(self, _raw: int) -> None:
        self.value_changed.emit(self.Value())

    def validate(self, text: str, pos: int):
        if _blank(text, self._empty):
            return QValidator.State.Acceptable
        return super().validate(text, pos)

    def valueFromText(self, text: str) -> int:
        return self.minimum() if _blank(text, self._empty) else super().valueFromText(text)

    def Value(self) -> int | None:
        return _read(self, self.value(), self._empty)

    def Set_value(self, value) -> None:
        _write(self, value, self._empty, int)


class Float_Spin(QDoubleSpinBox):
    """실수 하나 - 스핀박스

    Attributes:
        value_changed: 바뀐 값 또는 None
    """

    value_changed = Signal(object)

    def __init__(self, min: float, max: float, default: float | None, step: float = 0.05,
                 decimals: int = 2, empty: str | None = None,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            min: 하한
            max: 상한
            default: 초기값 - None 은 `empty` 가 있을 때만
            step: 증감 단위
            decimals: 소수 자릿수 - 값도 이 자릿수로 반올림됨
            empty: 빈 값의 표시 - 없으면 빈 값 금지
        """
        super().__init__(parent)
        self._empty = empty
        self.setDecimals(decimals)      # 범위보다 먼저 - 범위도 이 자릿수로 반올림됨
        _range(self, min, max, step, empty)
        self.Set_value(default)
        self.valueChanged.connect(self._on_changed)

    def _on_changed(self, _raw: float) -> None:
        self.value_changed.emit(self.Value())

    def validate(self, text: str, pos: int):
        if _blank(text, self._empty):
            return QValidator.State.Acceptable
        return super().validate(text, pos)

    def valueFromText(self, text: str) -> float:
        return self.minimum() if _blank(text, self._empty) else super().valueFromText(text)

    def Value(self) -> float | None:
        return _read(self, self.value(), self._empty)

    def Set_value(self, value) -> None:
        _write(self, value, self._empty, float)


# ── 슬라이더를 더한 스핀박스 ──────────────────────────────────────────────────
class _Snap_slider(QSlider):
    """snap 지점 가까이에서 그 지점으로 맞춰지는 가로 슬라이더

    맞춰지는 거리는 범위의 3 %
    """

    _SNAP_RATIO = 0.03

    def __init__(self, snaps: list[int] | None = None,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            snaps: snap 지점의 슬라이더 위치 - 범위 밖은 무시
        """
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._snaps = list(snaps or [])
        self._snapping = False
        self.valueChanged.connect(self._snap)

    def _tolerance(self) -> int:
        return max(1, round((self.maximum() - self.minimum()) * self._SNAP_RATIO))

    def _snap(self, value: int) -> None:
        # `setValue` 가 이 slot 을 다시 호출 - 재진입 방지
        if self._snapping or not self._snaps:
            return
        _near = min(self._snaps, key=lambda _s: abs(_s - value))
        if _near != value and abs(_near - value) <= self._tolerance():
            self._snapping = True
            self.setValue(_near)
            self._snapping = False

    def paintEvent(self, event) -> None:
        """기본 슬라이더 위에 snap 지점의 눈금을 그림"""
        super().paintEvent(event)
        if not self._snaps:
            return
        _opt = QStyleOptionSlider()
        self.initStyleOption(_opt)
        _groove = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, _opt, QStyle.SubControl.SC_SliderGroove, self)
        _handle = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, _opt, QStyle.SubControl.SC_SliderHandle, self)
        _span = _groove.width() - _handle.width()

        _painter = QPainter(self)
        _painter.setPen(QPen(self.palette().mid().color(), 1))
        for _s in self._snaps:
            if not self.minimum() <= _s <= self.maximum():
                continue
            _x = _groove.left() + _handle.width() / 2 + QStyle.sliderPositionFromValue(
                self.minimum(), self.maximum(), _s, _span)
            _painter.drawLine(int(_x), _groove.top(), int(_x), _groove.top() + 3)


class _Slider_spin(QWidget):
    """스핀박스와 슬라이더의 부모 - 값은 스핀박스에, 슬라이더 위치 <-> 값의 변환은 하위 클래스

    빈 값이면 슬라이더는 하한에서 `empty` 속성이 켜짐 - 누르거나 끌면 값이 생김

    Attributes:
        value_changed: 바뀐 값 또는 None
    """

    value_changed = Signal(object)

    def __init__(self, spin: Int_Spin | Float_Spin, positions: int,
                 snaps: list[int] | None, parent: QWidget | None) -> None:
        """
        Args:
            spin: 값을 가지는 스핀박스
            positions: 슬라이더의 마지막 위치 - 0 부터
            snaps: snap 지점의 슬라이더 위치
        """
        super().__init__(parent)
        _lay = QHBoxLayout(self)
        _lay.setContentsMargins(0, 0, 0, 0)

        self._spin = spin
        self._slider = _Snap_slider(snaps)
        self._slider.setRange(0, positions)
        _lay.addWidget(self._slider, stretch=1)
        _lay.addWidget(self._spin)
        self._follow()

        self._spin.value_changed.connect(self._on_spin)
        self._slider.valueChanged.connect(self._on_slider)
        self._slider.sliderPressed.connect(self._on_pressed)

    def _position(self, value: Any) -> int:
        """값 -> 슬라이더 위치"""
        raise NotImplementedError(f"{type(self).__name__}._position")

    def _value_at(self, position: int) -> Any:
        """슬라이더 위치 -> 값"""
        raise NotImplementedError(f"{type(self).__name__}._value_at")

    def _follow(self) -> None:
        """슬라이더를 스핀박스의 값에 맞춤 - 신호 없음"""
        _v = self._spin.Value()
        self._slider.blockSignals(True)
        self._slider.setValue(0 if _v is None else self._position(_v))
        self._slider.blockSignals(False)
        self._slider.setProperty(_EMPTY, _v is None)
        self._slider.style().polish(self._slider)

    def _on_spin(self, _value: Any) -> None:
        self._follow()
        self._emit()

    def _on_slider(self, position: int) -> None:
        # snap 이 이 신호 안에서 위치를 바꿈 - 이전 위치로 온 바깥 호출은 무시
        if position != self._slider.value():
            return
        self._spin.Set_value(self._value_at(position))
        self._follow()
        self._emit()

    def _on_pressed(self) -> None:
        # 빈 값에서 하한을 누르면 `valueChanged` 가 없음 - 그 위치의 값으로 변경
        if self._spin.Value() is None:
            self._on_slider(self._slider.value())

    def _emit(self) -> None:
        self.value_changed.emit(self.Value())

    def Value(self) -> Any:
        return self._spin.Value()

    def Set_value(self, value) -> None:
        self._spin.Set_value(value)
        self._follow()


class Int_Slider(_Slider_spin):
    """정수 하나 - 슬라이더와 스핀박스"""

    def __init__(self, min: int, max: int, default: int | None, step: int = 1,
                 snaps: list[int] | None = None, empty: str | None = None,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            min: 하한
            max: 상한
            default: 초기값 - None 은 `empty` 가 있을 때만
            step: 슬라이더와 스핀박스의 증감 단위
            snaps: snap 지점의 값
            empty: 빈 값의 표시 - 없으면 빈 값 금지
        """
        self._min = min
        self._step = step
        super().__init__(Int_Spin(min, max, default, step, empty),
                         (max - min) // step,
                         [(_s - min) // step for _s in snaps or []], parent)

    def _position(self, value: int) -> int:
        return (value - self._min) // self._step

    def _value_at(self, position: int) -> int:
        return self._min + position * self._step


class Float_Slider(_Slider_spin):
    """실수 하나 - 슬라이더와 스핀박스"""

    def __init__(self, min: float, max: float, default: float | None, step: float = 0.05,
                 decimals: int = 2, empty: str | None = None,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            min: 하한
            max: 상한
            default: 초기값 - None 은 `empty` 가 있을 때만
            step: 슬라이더와 스핀박스의 증감 단위
            decimals: 소수 자릿수 - 값도 이 자릿수로 반올림됨
            empty: 빈 값의 표시 - 없으면 빈 값 금지
        """
        self._min = min
        self._step = step
        super().__init__(Float_Spin(min, max, default, step, decimals, empty),
                         round((max - min) / step), None, parent)

    def _position(self, value: float) -> int:
        return round((float(value) - self._min) / self._step)

    def _value_at(self, position: int) -> float:
        return round(self._min + position * self._step, 8)
