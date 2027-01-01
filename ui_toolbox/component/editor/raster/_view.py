"""`Raster_Editor` 의 캔버스 `_View` - 영상과 층의 표시, 확대와 이동, 포인터의 좌표 변환"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
)

#: 휠 한 단계의 배율, 배율의 하한과 상한
_STEP, _ZOOM_MIN, _ZOOM_MAX = 1.15, 0.02, 64.0


def To_qimage(image: np.ndarray) -> QImage:
    """영상 배열 -> `QImage` - 픽셀을 복사

    Args:
        image: gray `(H, W)` 는 uint8 또는 uint16,
            BGR `(H, W, 3)` 과 BGRA `(H, W, 4)` 는 uint8

    Raises:
        ValueError: 지원하지 않는 모양이나 자료형
    """
    a = np.ascontiguousarray(image)
    h, w = a.shape[:2]
    if a.ndim == 2 and a.dtype == np.uint16:
        return QImage(a.data, w, h, 2 * w, QImage.Format.Format_Grayscale16).copy()
    if a.dtype != np.uint8:
        raise ValueError(f"image {a.dtype} {a.shape} - expected uint8, or uint16 for gray")
    if a.ndim == 2:
        return QImage(a.data, w, h, w, QImage.Format.Format_Grayscale8).copy()
    if a.ndim == 3 and a.shape[2] == 3:
        return QImage(a.data, w, h, 3 * w, QImage.Format.Format_BGR888).copy()
    if a.ndim == 3 and a.shape[2] == 4:
        # `Format_ARGB32` 의 메모리 순서는 little-endian 에서 BGRA
        return QImage(a.data, w, h, 4 * w, QImage.Format.Format_ARGB32).copy()
    raise ValueError(f"image shape {a.shape} - expected (H, W) / (H, W, 3) / (H, W, 4)")


class _View(QGraphicsView):
    """영상 한 장과 그 위의 층을 표시하는 캔버스

    - 장면의 좌표는 원본 픽셀의 실수 - 픽셀 `(x, y)` 의 범위는 `[x, x + 1) x [y, y + 1)`
    - 휠은 커서를 기준으로 확대, 가운데 버튼이나 Ctrl + 왼쪽 버튼의 드래그는 이동
    - fit 은 영상 전체 또는 표시 범위에 맞춘 상태 - 창의 크기가 바뀌어도 유지
    - 포인터의 좌표는 영상과 표시 범위 안으로 제한 - 영상이 없으면 신호 없음

    Attributes:
        pressed: 좌클릭 - `(x, y)`
        moved: 포인터 이동 - `(x, y)`, 누르지 않은 동안에도 발생
        released: 좌클릭 해제 - `((x, y), 드래그인지)`
        right_pressed: 우클릭 - `(x, y)`
        zoom_changed: 바뀐 배율 - fit 이면 `0.0`
    """

    pressed       = Signal(object)
    moved         = Signal(object)
    released      = Signal(object, bool)
    right_pressed = Signal(object)
    zoom_changed  = Signal(float)

    def __init__(self) -> None:
        self._scene = QGraphicsScene()
        super().__init__(self._scene)
        self._scene.setParent(self)
        self._image = QGraphicsPixmapItem()
        self._image.setZValue(0)
        self._image.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
        self._scene.addItem(self._image)
        self._size: tuple[int, int] | None = None
        self._array: np.ndarray | None = None           # 받은 배열 그대로
        self._crop: QRectF | None = None
        self._fit = True
        self._pan: QPointF | None = None
        self._down: QPointF | None = None               # 좌클릭한 화면 위치 - 드래그 판정용
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        # 확대해도 픽셀 경계를 유지
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        self.setMouseTracking(True)
        self.setMinimumSize(160, 120)

    # ── 영상, 층 ──────────────────────────────────────────────────────────────
    def Set_image(self, image: np.ndarray, keep_view: bool) -> None:
        q = To_qimage(image)
        self._image.setPixmap(QPixmap.fromImage(q))
        self._array = image
        same = self._size == (q.height(), q.width())
        if self._size is not None and not same:         # 앞 영상의 픽셀로 정한 범위
            self._crop = None
        self._size = (q.height(), q.width())
        if keep_view and same:
            return
        self._apply_range()
        self.Reset_zoom()

    def Clear_image(self) -> None:
        self._image.setPixmap(QPixmap())
        self._size = None
        self._array = None
        self._crop = None
        self.viewport().update()

    def Image(self) -> np.ndarray | None:
        return self._array

    def Crop(self) -> QRectF | None:
        return self._crop

    def Set_crop(self, rect: tuple[int, int, int, int] | None) -> None:
        crop = None if rect is None else QRectF(*rect)
        if crop == self._crop:
            return
        self._crop = crop
        if self._size is not None:
            self._apply_range()
            self.Reset_zoom()
        self.viewport().update()

    def _apply_range(self) -> None:
        h, w = self._size
        self._scene.setSceneRect(self._crop if self._crop is not None else QRectF(0, 0, w, h))

    def Source_size(self) -> tuple[int, int] | None:
        return self._size

    def Add_layer(self, item: QGraphicsItem, z: float) -> None:
        if z <= 0:
            raise ValueError(f"z {z} - must be above the image (0)")
        item.setZValue(z)
        self._scene.addItem(item)

    # ── 확대 ──────────────────────────────────────────────────────────────────
    def Is_fit(self) -> bool:
        return self._fit

    def Effective_zoom(self) -> float:
        return self.transform().m11()

    def Set_zoom(self, zoom: float) -> None:
        z = max(_ZOOM_MIN, min(_ZOOM_MAX, zoom))
        t = self.transform()
        self.setTransform(t.scale(z / t.m11(), z / t.m11()))
        self._fit = False
        self.zoom_changed.emit(z)

    def Reset_zoom(self) -> None:
        if self._size is None:
            return
        self.resetTransform()
        self.fitInView(self._scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        self._fit = True
        self.zoom_changed.emit(0.0)

    def Focus(self, x: int, y: int, w: int, h: int, pad: float) -> None:
        seen = self.mapToScene(self.viewport().rect()).boundingRect()
        if self._fit or w > seen.width() or h > seen.height():
            m = max(w, h) * pad
            self.fitInView(QRectF(x - m, y - m, w + 2 * m, h + 2 * m), Qt.AspectRatioMode.KeepAspectRatio)
            self.Set_zoom(max(_ZOOM_MIN, min(_ZOOM_MAX, self.Effective_zoom())))
        self.centerOn(x + w / 2, y + h / 2)

    # ── Qt 이벤트 ─────────────────────────────────────────────────────────────
    def drawForeground(self, painter, rect):
        if self._crop is None:
            return
        outside = QPainterPath()
        outside.addRect(rect)
        inner = QPainterPath()
        inner.addRect(self._crop)
        painter.fillPath(outside.subtracted(inner), self.palette().window())

    def wheelEvent(self, event):
        turn = event.angleDelta().y()
        if turn == 0:                                   # 가로 휠
            return
        before = self.mapToScene(event.position().toPoint())
        self.Set_zoom(self.Effective_zoom() * (_STEP if turn > 0 else 1.0 / _STEP))
        d = self.mapToScene(event.position().toPoint()) - before
        self.translate(d.x(), d.y())

    def mousePressEvent(self, event):
        ctrl = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        if event.button() == Qt.MouseButton.MiddleButton or (event.button() == Qt.MouseButton.LeftButton and ctrl):
            self._pan = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        p = self._point(event)
        if p is not None and event.button() == Qt.MouseButton.LeftButton:
            self._down = event.position()
            self.pressed.emit(p)
        elif p is not None and event.button() == Qt.MouseButton.RightButton:
            self.right_pressed.emit(p)

    def mouseMoveEvent(self, event):
        if self._pan is not None:
            d = event.position() - self._pan
            self._pan = event.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(d.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(d.y()))
            return
        p = self._point(event)
        if p is not None:
            self.moved.emit(p)

    def mouseReleaseEvent(self, event):
        if self._pan is not None:
            self._pan = None
            self.unsetCursor()
            return
        p = self._point(event)
        if p is not None and event.button() == Qt.MouseButton.LeftButton and self._down is not None:
            _dragged = (event.position() - self._down).manhattanLength() >= QApplication.startDragDistance()
            self._down = None
            self.released.emit(p, _dragged)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._fit:
            self.Reset_zoom()

    def _point(self, event) -> tuple[float, float] | None:
        """이벤트의 위치 -> 원본 픽셀의 좌표 - 영상이 없으면 None"""
        if self._size is None:
            return None
        p = self.mapToScene(event.position().toPoint())
        h, w = self._size
        r = self._crop if self._crop is not None else QRectF(0, 0, w, h)
        return (min(max(p.x(), max(r.left(), 0.0)), min(r.right(), w) - 1e-6),
                min(max(p.y(), max(r.top(), 0.0)), min(r.bottom(), h) - 1e-6))
