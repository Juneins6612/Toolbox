"""제목 줄 `Head` - 한 줄에 제목, 구분선, 오른쪽 끝의 자식"""

from __future__ import annotations

from typing import ClassVar

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLayout, QWidget

from .._adapter import Adapter
from ._line import Line


class Head_Adapter(Adapter):
    """자식을 제목 줄의 오른쪽 끝에 순서대로 배치"""

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.Add(child)


class Head(QWidget):
    """제목 줄 하나

    - 구분선은 비공개 `Line` - 종류는 인자 `line`, style 은 QSS 의 `Head Line`
    - 인자 `title` 은 이 줄의 제목 - `Adapter.Add` 의 `title` 은 부모가 쓰는 별개의 값
    """

    ADAPTER: ClassVar[type[Adapter]] = Head_Adapter

    def __init__(self, title: str = "", line: str = "thin", parent: QWidget | None = None) -> None:
        """
        Args:
            title: 제목 - 빈 문자열이면 숨김
            line: 구분선의 종류 - `_line` 의 `KINDS` 중 하나

        Raises:
            ValueError: 모르는 `line`
        """
        super().__init__(parent)
        self._row = QHBoxLayout()
        self._row.setContentsMargins(0, 0, 0, 0)
        self._title = QLabel(title)
        self._title.setVisible(bool(title))
        self._line = Line(line)
        self._row.addWidget(self._title)
        self._row.addWidget(self._line, 1)
        self._arrange(self._row)

    def _arrange(self, row: QLayout) -> None:
        """제목 줄을 위젯의 배치로 설정 - 다른 배치에 넣는 하위 클래스가 재정의"""
        self.setLayout(row)

    def Add(self, child: QWidget) -> None:
        """오른쪽 끝에 하나 추가"""
        self._row.addWidget(child)

    def Lead(self, child: QWidget) -> None:
        """제목 앞에 하나 추가 - 접기 버튼 등"""
        self._row.insertWidget(0, child)

    def Title(self) -> str:
        """제목 문자열"""
        return self._title.text()
