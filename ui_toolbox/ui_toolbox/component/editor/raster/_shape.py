"""도형을 그리는 도구 `Shape_Tool` - 상자, 다각형"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut

from .._base import Draw_Tool
from .._tool import Tool
from ._preview import Preview

#: 미리보기의 z
_Z = 900.0


class Shape_Tool(Draw_Tool):
    """상자와 다각형 - 가로나 세로가 편집기의 `min_size` 보다 작으면 신호 없음

    - 상자 : 드래그 - 놓으면 `box` 발생
    - 다각형 : 클릭으로 점 추가, 우클릭으로 마지막 점 제거
    - 다각형의 완성 : 점이 셋 이상일 때 C 나 Enter - `vertices` 발생
    """

    TOOLS = (Tool("box", "edit", "▭", "상자", "R", "끌어서 상자"),
             Tool("polygon", "edit", "⬠", "다각형", "P", "클릭으로 점, 우클릭으로 점 빼기, C / Enter 로 닫음"))

    def __init__(self, editor) -> None:
        super().__init__(editor)
        self._preview = Preview(editor, _Z)
        self._start: tuple[float, float] | None = None     # 상자의 시작점
        self._points: list[tuple[float, float]] = []       # 다각형의 점
        for _key in (Qt.Key.Key_C, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            _sc = QShortcut(QKeySequence(_key), editor)
            _sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            _sc.activated.connect(self._close)

    def _show(self, points: list[tuple[float, float]], closed: bool) -> None:
        """도형의 외곽선을 표시"""
        self._preview.Outline(points, closed)

    # ── 포인터 ────────────────────────────────────────────────────────────────
    def Press(self, point) -> None:
        if self._e.Tool() == "box":
            self._start = point
        else:
            self._points.append(point)
            self._show_polygon(point)

    def Move(self, point) -> None:
        if self._e.Tool() == "box":
            if self._start is not None:
                (_x0, _y0), (_x1, _y1) = self._start, point
                self._show([(_x0, _y0), (_x1, _y0), (_x1, _y1), (_x0, _y1)], closed=True)
        elif self._points:
            self._show_polygon(point)

    def Release(self, point) -> None:
        if self._e.Tool() != "box" or self._start is None:
            return
        _box = np.array([np.minimum(self._start, point), np.maximum(self._start, point)], dtype=float)
        self.Clear_transient()
        if np.all(_box[1] - _box[0] >= self._e.min_size):
            self._e.box.emit(_box, "box")

    def Right(self, point) -> None:
        if self._e.Tool() == "polygon" and self._points:
            self._points.pop()
            self._show_polygon(point)

    # ── 다각형 ────────────────────────────────────────────────────────────────
    def _show_polygon(self, cursor) -> None:
        """추가한 점과 커서를 잇는 외곽선을 표시 - 점이 셋 이상이면 닫힌 도형"""
        self._preview.Clear()
        if self._points:
            self._show(self._points + [cursor], closed=len(self._points) >= 3)

    def _close(self) -> None:
        if self._e.Tool() != "polygon" or not self._e.isEnabled() or len(self._points) < 3:
            return
        _v = np.asarray(self._points, dtype=float)
        if np.any(_v.max(axis=0) - _v.min(axis=0) < self._e.min_size):
            return                                      # 점을 더 추가할 수 있게 유지
        self.Clear_transient()
        self._e.vertices.emit(_v, True, 0.0, "polygon")

    def Clear_transient(self) -> None:
        self._start = None
        self._points = []
        self._preview.Clear()

    def Busy(self) -> bool:
        return self._start is not None or bool(self._points)
