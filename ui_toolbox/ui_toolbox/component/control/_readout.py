"""읽기 전용 control - 모든 자료형"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QWidget


class Readout(QLabel):
    """값 하나를 표시 - 사용자는 수정 불가

    값은 받은 그대로 보관 - `Value` 가 같은 자료형을 반환

    Attributes:
        value_changed: control 의 이름 규약용 - 발생하지 않음
    """

    value_changed = Signal(object)

    def __init__(self, default: Any = None,
                 display: Callable[[Any], str] | None = None,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            default: 초기값
            display: 값 -> 표시할 문자열 - 없으면 `str`, 목록은 쉼표로 연결,
                None 은 항상 빈 문자열
        """
        super().__init__(parent)
        self._display = display
        self.Set_value(default)

    def _text(self, value: Any) -> str:
        """값 -> 표시할 문자열"""
        if value is None:
            return ""
        if self._display is not None:
            return self._display(value)
        if isinstance(value, (list, tuple)):
            return ", ".join(str(_v) for _v in value)
        return str(value)

    def Value(self) -> Any:
        return self._value

    def Set_value(self, value) -> None:
        self._value = value
        self.setText(self._text(value))
