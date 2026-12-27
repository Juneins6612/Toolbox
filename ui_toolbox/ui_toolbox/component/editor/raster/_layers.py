"""영상 위에 겹치는 층 `Piece_Layer` - 좌표는 원본 픽셀, 그리기만"""

from __future__ import annotations

import numpy as np
from PySide6.QtGui import QPixmap, QTransform
from PySide6.QtWidgets import QGraphicsItemGroup, QGraphicsPixmapItem

from ._view import To_qimage


class Piece_Layer(QGraphicsItemGroup):
    """영상 조각의 목록 - 원본 픽셀의 `(x, y, w, h)` 에 크기를 맞춤, 뒤의 조각이 위"""

    def __init__(self):
        super().__init__()
        self._items: list[QGraphicsPixmapItem] = []

    def Set_pieces(
        self, pieces: list[tuple[tuple[int, int, int, int], np.ndarray]]
    ) -> None:
        """`((x, y, w, h), 영상)` 의 목록으로 교체 - 빈 목록이면 비움"""
        for item in self._items:
            self.removeFromGroup(item)
            if item.scene() is not None:
                item.scene().removeItem(item)
        self._items = []
        for (x, y, w, h), image in pieces:
            item = QGraphicsPixmapItem(QPixmap.fromImage(To_qimage(image)))
            item.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
            item.setTransform(QTransform.fromScale(w / image.shape[1], h / image.shape[0]))
            item.setPos(x, y)
            self.addToGroup(item)
            self._items.append(item)
