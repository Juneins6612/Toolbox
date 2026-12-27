"""구분선 `Line` - 종류 넷, 가로 또는 세로"""

from __future__ import annotations

from PySide6.QtCore import Property, QPointF, Qt
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

#: 선의 종류
KINDS = ("blank", "dash", "thick", "thin")

#: 종류 -> 기본 굵기(px)
WIDTHS = {"blank": 1, "dash": 1, "thick": 3, "thin": 1}


class Line(QWidget):
    """구분선 하나

    - 종류 `blank` 는 선 없이 공간만 차지
    - 종류별 style 은 QSS 의 `Line[kind="thick"]`
    - 굵기는 QSS 의 `qproperty-line_width` 로 변경
    - 색은 QSS 의 `color` - palette 의 `WindowText` 로 그림
    - 선 방향으로 늘어나고, 직각 방향은 굵기로 고정
    """

    def __init__(self, kind: str = "thin", vertical: bool = False, parent: QWidget | None = None) -> None:
        """
        Args:
            kind: 선의 종류 - `KINDS` 중 하나
            vertical: 세로 선인지

        Raises:
            ValueError: 모르는 `kind`
            TypeError: bool 이 아닌 `vertical`
        """
        if kind not in KINDS:
            raise ValueError(f"line kind {kind!r} - known {list(KINDS)}")
        if not isinstance(vertical, bool):
            raise TypeError(f"vertical must be true or false - got {vertical!r}")
        super().__init__(parent)
        self._kind = kind
        self._vertical = vertical
        self._width = WIDTHS[kind]
        self._fit()

    def _get_kind(self) -> str:
        return self._kind

    #: 선의 종류 - QSS selector 용, 읽기 전용
    kind = Property(str, _get_kind)

    def _get_width(self) -> int:
        return self._width

    def _set_width(self, value: int) -> None:
        self._width = value
        self._fit()
        self.update()

    #: 굵기(px)
    line_width = Property(int, _get_width, _set_width)

    def _fit(self) -> None:
        """직각 방향의 크기를 굵기로 고정, 선 방향은 늘어나게 설정"""
        if self._vertical:
            self.setFixedWidth(self._width)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        else:
            self.setFixedHeight(self._width)
            self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event) -> None:
        if self._kind == "blank":
            return
        _style = Qt.PenStyle.DashLine if self._kind == "dash" else Qt.PenStyle.SolidLine
        _pen = QPen(self.palette().color(QPalette.ColorRole.WindowText), self._width, _style)
        _pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        _painter = QPainter(self)
        _painter.setPen(_pen)
        _mid = self._width / 2
        if self._vertical:
            _painter.drawLine(QPointF(_mid, 0), QPointF(_mid, self.height()))
        else:
            _painter.drawLine(QPointF(0, _mid), QPointF(self.width(), _mid))
        _painter.end()
