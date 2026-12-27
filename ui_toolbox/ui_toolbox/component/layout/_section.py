"""구역 `Section` - `Head` 와 그 아래의 본문"""

from __future__ import annotations

from typing import ClassVar

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLayout, QVBoxLayout, QWidget

from .._adapter import Adapter
from ._head import Head, Head_Adapter

#: `place` 의 `slot` 에 허용하는 값
_SLOTS = ("head", "body")


class _Section_Adapter(Head_Adapter):
    """자식을 `place` 의 `slot` 에 따라 배치

    `head` 는 제목 줄의 오른쪽 끝, `body` 는 본문 - 없으면 `body`
    """

    PLACE = frozenset({"slot"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _slot = place.get("slot", "body")
        if _slot not in _SLOTS:
            raise ValueError(f"slot {_slot!r} - known {list(_SLOTS)}")
        if _slot == "head":
            holder.Add(child)
        else:
            holder.Add_body(child)


class Section(Head):
    """구역 하나 - 제목 줄과 본문

    - 접기는 본문을 숨기고 `folded` 로 알리는 것까지 - 버튼과 크기 조절은 밖에서
    - 여러 구역을 쌓는 것은 부모(`QSplitter`, `QVBoxLayout`)의 일

    Attributes:
        folded: 본문을 숨기거나 표시함 - 숨기면 True
    """

    ADAPTER: ClassVar[type[Adapter]] = _Section_Adapter

    folded = Signal(bool)

    def __init__(self, title: str = "", line: str = "thin", tooltip: str = "", parent: QWidget | None = None) -> None:
        """
        Args:
            title: 제목 - 빈 문자열이면 숨김
            line: 구분선의 종류 - `_line` 의 `KINDS` 중 하나
            tooltip: 구역의 툴팁 - 빈 문자열이면 없음

        Raises:
            ValueError: 모르는 `line`
            TypeError: 문자열이 아닌 `tooltip`
        """
        if not isinstance(tooltip, str):
            raise TypeError(f"tooltip must be text - got {tooltip!r}")
        super().__init__(title, line, parent)
        self.setToolTip(tooltip)

    def _arrange(self, row: QLayout) -> None:
        """제목 줄 아래에 본문을 배치"""
        self._body = QWidget()
        self._body_lay = QVBoxLayout(self._body)
        self._body_lay.setContentsMargins(0, 0, 0, 0)
        _lay = QVBoxLayout(self)
        _lay.setContentsMargins(0, 0, 0, 0)
        _lay.setSpacing(0)
        _lay.addLayout(row)
        _lay.addWidget(self._body, 1)

    def Add_body(self, child: QWidget) -> None:
        """본문 끝에 하나 추가"""
        self._body_lay.addWidget(child)

    def Set_folded(self, folded: bool) -> None:
        """본문을 숨기거나 표시 - 상태가 바뀔 때만 `folded` 발생"""
        if folded == self.Is_folded():
            return
        self._body.setHidden(folded)
        self.folded.emit(folded)

    def Is_folded(self) -> bool:
        """본문을 숨겼는지 - 부모가 숨겨진 것과는 무관"""
        return self._body.isHidden()

    def Head_height(self) -> int:
        """제목 줄의 높이 - 접힌 구역의 높이로 사용"""
        return self._row.sizeHint().height()
