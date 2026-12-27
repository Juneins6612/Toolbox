"""bool 하나를 읽고 쓰는 control - 체크박스, 토글 버튼"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QPushButton, QWidget


class Bool_Check(QCheckBox):
    """체크박스

    Attributes:
        value_changed: 바뀐 값
    """

    value_changed = Signal(bool)

    def __init__(self, default: bool = False, text: str = "",
                 parent: QWidget | None = None) -> None:
        """
        Args:
            default: 초기값
            text: 체크박스 옆의 텍스트
        """
        super().__init__(text, parent)
        self.Set_value(default)
        self.toggled.connect(self._on_changed)

    def _on_changed(self, v: bool) -> None:
        self.value_changed.emit(v)

    def Value(self) -> bool:
        return self.isChecked()

    def Set_value(self, value) -> None:
        self.blockSignals(True)
        self.setChecked(bool(value))
        self.blockSignals(False)


class Bool_Toggle(QPushButton):
    """눌린 상태가 유지되는 버튼

    Attributes:
        value_changed: 바뀐 값
    """

    value_changed = Signal(bool)

    def __init__(self, text: str, default: bool = False,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            text: 버튼의 텍스트
            default: 초기값
        """
        super().__init__(text, parent)
        self.setCheckable(True)
        self.Set_value(default)
        self.toggled.connect(self._on_changed)

    def _on_changed(self, v: bool) -> None:
        self.value_changed.emit(v)

    def Value(self) -> bool:
        return self.isChecked()

    def Set_value(self, value) -> None:
        self.blockSignals(True)
        self.setChecked(bool(value))
        self.blockSignals(False)
