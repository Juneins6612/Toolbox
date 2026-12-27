"""후보에서 고르는 control - 하나는 라디오 버튼과 콤보박스, 여럿은 체크박스

- 후보는 모든 값 - 표시는 `str(후보)`, 값은 후보 그대로
- `Set_value(None)` 은 기본값으로 - 기본값은 후보(`default`) 또는 그 번호(`default_at`)
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractButton,
    QBoxLayout,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QRadioButton,
    QWidget,
)


def _index(options: list[Any], value: Any, owner: QWidget) -> int:
    """후보의 번호

    Raises:
        ValueError: 후보에 없는 값
    """
    if value not in options:
        raise ValueError(f"{type(owner).__name__}: {value!r} not in options {options}")
    return options.index(value)


def _at(options: list[Any], at: int, owner: QWidget) -> int:
    """범위를 검사한 번호

    Raises:
        ValueError: 범위 밖의 번호
    """
    if not 0 <= at < len(options):
        raise ValueError(f"{type(owner).__name__}: index {at} out of range - {len(options)} options")
    return at


def _fallback_one(options: list[Any], default: Any, default_at: int | None,
                  owner: QWidget) -> int:
    """하나를 고르는 control 의 기본 번호

    Raises:
        ValueError: `default`, `default_at` 이 둘 다 있거나 없음, 후보 밖
    """
    if (default is None) == (default_at is None):
        raise ValueError(f"{type(owner).__name__}: give exactly one of default / default_at")
    return (_index(options, default, owner) if default_at is None
            else _at(options, default_at, owner))


def _fallback_many(options: list[Any], default: list[Any] | None,
                   default_at: list[int] | None, owner: QWidget) -> set[int]:
    """여럿을 고르는 control 의 기본 번호 - 둘 다 없으면 빈 집합

    Raises:
        ValueError: `default`, `default_at` 이 둘 다 있음, 후보 밖
    """
    if default is not None and default_at is not None:
        raise ValueError(f"{type(owner).__name__}: give at most one of default / default_at")
    if default_at is not None:
        return {_at(options, _a, owner) for _a in default_at}
    return {_index(options, _v, owner) for _v in default or []}


class _Button_group(QWidget):
    """후보마다 버튼 하나를 한 줄로 배치하는 부모

    Attributes:
        value_changed: 바뀐 값
    """

    value_changed = Signal(object)

    def __init__(self, options: list[Any], button: type[QAbstractButton], exclusive: bool,
                 vertical: bool, parent: QWidget | None) -> None:
        """
        Args:
            options: 후보 - 표시하는 순서
            button: 버튼 클래스
            exclusive: 하나만 고를 수 있는지
            vertical: 세로로 배치하는지

        Raises:
            TypeError: bool 이 아닌 `vertical`
        """
        if not isinstance(vertical, bool):
            raise TypeError(f"vertical must be bool - got {vertical!r}")
        super().__init__(parent)
        self._options = list(options)
        _lay = QBoxLayout(QBoxLayout.Direction.TopToBottom if vertical
                          else QBoxLayout.Direction.LeftToRight, self)
        _lay.setContentsMargins(0, 0, 0, 0)
        self._group = QButtonGroup(self)
        self._group.setExclusive(exclusive)
        for _at_, _o in enumerate(self._options):
            _b = button(str(_o))
            self._group.addButton(_b, _at_)
            _lay.addWidget(_b)
        self._group.idClicked.connect(self._on_changed)

    def _on_changed(self, _id: int) -> None:
        self.value_changed.emit(self.Value())

    def _check(self, picked: set[int]) -> None:
        """그 번호의 버튼만 선택 - `idClicked` 는 사용자의 클릭에만 발생"""
        for _a in range(len(self._options)):
            self._group.button(_a).setChecked(_a in picked)


class Choice_Radio(_Button_group):
    """후보 중 하나 - 라디오 버튼"""

    def __init__(self, options: list[Any], default: Any = None, default_at: int | None = None,
                 vertical: bool = False, parent: QWidget | None = None) -> None:
        """
        Args:
            options: 후보 - 표시하는 순서
            default: 기본값, 초기값
            default_at: 기본값의 번호 - `default` 대신
            vertical: 세로로 배치하는지
        """
        super().__init__(options, QRadioButton, True, vertical, parent)
        self._fallback = _fallback_one(self._options, default, default_at, self)
        self.Set_value(None)

    def Value(self) -> Any:
        return self._options[self._group.checkedId()]

    def Set_value(self, value) -> None:
        self._check({self._fallback if value is None
                     else _index(self._options, value, self)})


class Choices_Check(_Button_group):
    """후보 중 여럿 - 체크박스, 값의 순서는 후보의 순서"""

    def __init__(self, options: list[Any], default: list[Any] | None = None,
                 default_at: list[int] | None = None, vertical: bool = False,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            options: 후보 - 표시하는 순서
            default: 기본값, 초기값 - 없으면 아무것도 고르지 않음
            default_at: 기본값의 번호 - `default` 대신
            vertical: 세로로 배치하는지
        """
        super().__init__(options, QCheckBox, False, vertical, parent)
        self._fallback = _fallback_many(self._options, default, default_at, self)
        self.Set_value(None)

    def Value(self) -> list[Any]:
        return [_o for _a, _o in enumerate(self._options)
                if self._group.button(_a).isChecked()]

    def Set_value(self, value) -> None:
        self._check(self._fallback if value is None
                    else {_index(self._options, _v, self) for _v in value})


class Choice_Combo(QComboBox):
    """후보 중 하나 - 콤보박스

    Attributes:
        value_changed: 바뀐 값
    """

    value_changed = Signal(object)

    def __init__(self, options: list[Any], default: Any = None, default_at: int | None = None,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            options: 후보 - 표시하는 순서
            default: 기본값, 초기값
            default_at: 기본값의 번호 - `default` 대신
        """
        super().__init__(parent)
        self._options = list(options)
        self.addItems([str(_o) for _o in self._options])
        self._fallback = _fallback_one(self._options, default, default_at, self)
        self.Set_value(None)
        self.currentIndexChanged.connect(self._on_changed)

    def _on_changed(self, _at_: int) -> None:
        self.value_changed.emit(self.Value())

    def Value(self) -> Any:
        return self._options[self.currentIndex()]

    def Set_value(self, value) -> None:
        self.blockSignals(True)
        self.setCurrentIndex(self._fallback if value is None
                             else _index(self._options, value, self))
        self.blockSignals(False)
