"""그리는 중인 도형과 획의 미리보기 `Preview`"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsPathItem

from ._layers import Piece_Layer

#: 강조색으로 채울 때의 알파 - 0 ~ 255
_TINT = 64


def _bgr8(image: np.ndarray) -> np.ndarray:
    """gray, BGR, BGRA 영상 -> uint8 의 BGR"""
    if image.ndim == 2:
        _g = (image >> 8).astype(np.uint8) if image.dtype == np.uint16 else image
        return np.repeat(_g[..., None], 3, axis=2)
    return image[..., :3]


def _line(color, dash: bool) -> QGraphicsPathItem:
    """배율과 무관하게 화면에서 1 px 인 선"""
    _pen = QPen(QColor(color), 1.0)
    _pen.setCosmetic(True)
    if dash:
        _pen.setStyle(Qt.PenStyle.DashLine)
    _item = QGraphicsPathItem()
    _item.setPen(_pen)
    return _item


class Preview:
    """채운 영역과 외곽선 - 편집기의 층으로 추가

    외곽선은 검은 실선 위의 흰 점선 - 배경의 밝기와 무관하게 보이도록 색을 고정
    """

    def __init__(self, editor, z: float) -> None:
        """
        Args:
            editor: 미리보기를 표시할 `Raster_Editor`
            z: 채운 영역의 z - 외곽선은 그 위
        """
        self._e = editor
        self._fill = Piece_Layer()
        self._dark = _line(Qt.GlobalColor.black, dash=False)
        self._light = _line(Qt.GlobalColor.white, dash=True)
        editor.Add_layer(self._fill, z)
        editor.Add_layer(self._dark, z + 0.5)
        editor.Add_layer(self._light, z + 0.6)

    def Fill(self, mask: np.ndarray, original: bool) -> None:
        """`mask` 의 영역을 채워 표시 - 영상이 없거나 빈 `mask` 면 제거

        Args:
            mask: 영상과 같은 크기의 bool 배열
            original: 원본 영상으로 채우는지 - 위의 층이 지워진 것처럼 보임,
                False 면 반투명한 강조색
        """
        _image = self._e.Image()
        _ys, _xs = np.nonzero(mask) if _image is not None else ((), ())
        if len(_ys) == 0:
            self._fill.Set_pieces([])
            return
        _y0, _y1, _x0, _x1 = _ys.min(), _ys.max() + 1, _xs.min(), _xs.max() + 1
        _sel = mask[_y0:_y1, _x0:_x1]
        _bgra = np.zeros((_y1 - _y0, _x1 - _x0, 4), np.uint8)
        if original:
            _bgra[..., :3] = _bgr8(_image[_y0:_y1, _x0:_x1])
            _bgra[..., 3] = np.where(_sel, 255, 0)
        else:
            _c = self._e.palette().highlight().color()
            _bgra[..., :3] = (_c.blue(), _c.green(), _c.red())
            _bgra[..., 3] = np.where(_sel, _TINT, 0)
        self._fill.Set_pieces([((int(_x0), int(_y0), int(_x1 - _x0), int(_y1 - _y0)), _bgra)])

    def Outline(self, points, closed: bool) -> None:
        """`points` 를 잇는 외곽선을 표시 - 비면 제거"""
        _path = QPainterPath()
        _pts = [QPointF(float(_x), float(_y)) for _x, _y in points]
        if _pts:
            _path.moveTo(_pts[0])
            for _p in _pts[1:]:
                _path.lineTo(_p)
            if closed:
                _path.closeSubpath()
        self._dark.setPath(_path)
        self._light.setPath(_path)

    def Clear(self) -> None:
        self._fill.Set_pieces([])
        self._dark.setPath(QPainterPath())
        self._light.setPath(QPainterPath())
