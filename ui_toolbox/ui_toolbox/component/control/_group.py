"""여러 control 을 묶어 `{key: 값}` 하나로 읽고 쓰는 control"""

from __future__ import annotations

from typing import Any, ClassVar

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QWidget

from .._adapter import Adapter


class _Group_Adapter(Adapter):
    """한 행에 `title` 과 자식 하나 - key 는 자식의 `objectName`"""

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.Add(child.objectName(), child, title)


class Control_Group(QWidget):
    """control 의 묶음 - 값은 `{key: 값}`

    `Value`, `Set_value`, `value_changed` 가 없는 자식은 배치만 하고 값에서 제외

    Attributes:
        value_changed: 안의 control 하나가 바뀔 때의 전체 값
    """

    ADAPTER: ClassVar[type[Adapter]] = _Group_Adapter

    value_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controls: dict[str, QWidget] = {}
        QFormLayout(self)

    def Add(self, key: str, widget: QWidget, title: str = "") -> None:
        """한 행 추가 - control 이면 `key` 로 값에 포함

        Raises:
            KeyError: 이미 있는 key
        """
        if key in self._controls:
            raise KeyError(f"{key!r} is already in the group")
        self.layout().addRow(title, widget)
        if all(hasattr(widget, _a) for _a in ("Value", "Set_value", "value_changed")):
            self._controls[key] = widget
            widget.value_changed.connect(lambda *_: self.value_changed.emit(self.Value()))

    def Value(self) -> dict[str, Any]:
        """control 마다의 값 - 추가한 순서"""
        return {_k: _w.Value() for _k, _w in self._controls.items()}

    def Set_value(self, value: dict[str, Any]) -> None:
        """`value` 에 있는 key 의 control 만 변경 - 신호 없음

        Raises:
            TypeError: dict 가 아닌 `value`
            KeyError: 묶음에 없는 key
        """
        if not isinstance(value, dict):
            raise TypeError(f"group value must be a dict - got {type(value).__name__}")
        _lost = [_k for _k in value if _k not in self._controls]
        if _lost:
            raise KeyError(f"not in the group: {_lost}")
        for _k, _v in value.items():
            self._controls[_k].Set_value(_v)
