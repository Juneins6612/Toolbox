"""획을 그리는 도구 `Stroke_Tool` - 브러시, 지우개"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSpinBox

from .._base import Draw_Tool
from .._tool import Tool
from ._ops import Rasterize
from ._preview import Preview

#: 미리보기의 z
_Z = 900.0


class Stroke_Tool(Draw_Tool):
    """브러시와 지우개 - 드래그를 놓으면 `vertices` 발생

    - 칠하기와 지우기는 신호의 출처로 구분 - `brush`, `eraser`
    - 미리보기는 브러시면 강조색, 지우개면 원본 영상
    - 반경은 옵션이나 `[`, `]` 로 변경 - 원본 px 의 정수
    """

    TOOLS = (Tool("brush", "edit", "🖌", "브러시", "B", "끌어서 칠함"),
             Tool("eraser", "edit", "⌫", "지우개", "E", "끌어서 지움"))

    def __init__(self, editor) -> None:
        super().__init__(editor)
        self._preview = Preview(editor, _Z)
        self._path: list[tuple[float, float]] | None = None
        self._radius = QSpinBox()
        self._radius.setRange(1, 500)
        self._radius.setValue(editor.brush_radius)
        for _seq, _sign in (("[", -1.0), ("]", 1.0)):
            _sc = QShortcut(QKeySequence(_seq), editor)
            _sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            _sc.activated.connect(lambda s=_sign: self._step(s))

    def _step(self, sign: float) -> None:
        """반경을 한 단계 변경 - 이 도구를 선택한 동안만

        변경량은 화면에서 `brush_step` 만큼 - 원본 px 로 반올림, 최소 1 px
        """
        if self._e.Tool() not in ("brush", "eraser"):
            return
        _amount = max(1, round(self._e.brush_step / self._e.Effective_zoom()))
        self._radius.setValue(self._radius.value() + int(sign) * _amount)
        if self._path is not None:
            self._show()

    def Build_options(self, row: QHBoxLayout) -> None:
        row.addWidget(QLabel("반경"))
        row.addWidget(self._radius)

    def Press(self, point) -> None:
        self._path = [point]
        self._show()

    def Move(self, point) -> None:
        if self._path is not None:
            self._path.append(point)
            self._show()

    def Release(self, point) -> None:
        if self._path is None:
            return
        _v = np.asarray(self._path + [point], dtype=float)
        _key = self._e.Tool()
        self.Clear_transient()
        self._e.vertices.emit(_v, False, float(self._radius.value()), _key)

    def _show(self) -> None:
        """현재까지의 획을 미리보기로 표시"""
        _size = self._e.Source_size()
        if _size is None or not self._path:
            return
        _mask = Rasterize(np.asarray(self._path, dtype=float), False, float(self._radius.value()), _size)
        self._preview.Fill(_mask, original=self._e.Tool() == "eraser")

    def Clear_transient(self) -> None:
        self._path = None
        self._preview.Clear()

    def Busy(self) -> bool:
        return self._path is not None
