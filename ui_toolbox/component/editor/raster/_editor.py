"""영상 편집기 `Raster_Editor` - 도구가 없으면 영상 보기 전용"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRectF, Signal
from PySide6.QtWidgets import QGraphicsItem, QWidget

from .._base import Draw_Tool, Editor_Base
from ._preview import Preview
from ._shape import Shape_Tool
from ._stroke import Stroke_Tool
from ._view import _View

#: 올가미 미리보기의 z - 도구의 미리보기보다 위
_LASSO_Z = 1_000.0


class Raster_Editor(Editor_Base):
    """영상 한 장과 그 위의 층, 도구 - 좌표는 원본 픽셀의 `(x, y)`

    Attributes:
        hovered: 커서의 좌표 `(x, y)` - 도구나 편집 허용과 무관하게 발생
        zoom_changed: 바뀐 배율 - 영상 전체에 맞춘 상태면 `0.0`
    """

    TOOL_TYPES: tuple[type[Draw_Tool], ...] = (Shape_Tool, Stroke_Tool)

    hovered      = Signal(object)
    zoom_changed = Signal(float)

    def __init__(self, tools: list[str] | None = None, toolbar: str | None = "top", options: str | None = "top",
                 brush_radius: int = 5, brush_step: float = 1.0, min_size: int = 3,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            tools: 사용할 도구의 `key` - `box`, `polygon`, `brush`, `eraser`,
                없으면 보기 전용
            toolbar: 툴바의 위치 - `top`, `bottom`, `left`, `right`,
                None 이면 배치하지 않음
            options: 옵션의 위치 - `top`, `bottom`, None 이면 배치하지 않음
            brush_radius: 브러시와 지우개의 초기 반경 - 원본 px
            brush_step: 단축키 한 번에 바뀌는 반경 - 화면 px
            min_size: 상자와 다각형의 최소 가로, 세로 - 원본 px, 더 작으면 신호 없음

        Raises:
            ValueError: 모르거나 중복된 도구의 `key`, 모르는 위치
        """
        self.brush_radius = int(brush_radius)
        self.brush_step = float(brush_step)
        self.min_size = int(min_size)
        self._view = _View()
        super().__init__(self._view, list(tools or []), toolbar, options, parent)
        self._lasso_preview = Preview(self, _LASSO_Z)
        self._view.pressed.connect(self._press)
        self._view.moved.connect(self._move)
        self._view.moved.connect(self.hovered)
        self._view.released.connect(self._release)
        self._view.right_pressed.connect(self._right)
        self._view.zoom_changed.connect(self.zoom_changed)

    def _show_lasso(self, points: list[tuple[float, ...]] | None) -> None:
        if points is None:
            self._lasso_preview.Clear()
            return
        self._lasso_preview.Outline(points, closed=False)

    def Image(self) -> np.ndarray | None:
        """현재 영상 - `Set_image` 로 받은 배열 그대로, 없으면 None"""
        return self._view.Image()

    # ── 영상, 층 ──────────────────────────────────────────────────────────────
    def Set_image(self, image: np.ndarray, keep_view: bool = False) -> None:
        """영상을 교체

        Args:
            image: gray 는 uint8 또는 uint16, BGR 과 BGRA 는 uint8
            keep_view: 위치와 배율을 유지하는지 - 크기가 다르면 무시하고 영상 전체에 맞춤

        Raises:
            ValueError: 지원하지 않는 모양이나 자료형
        """
        self._view.Set_image(image, keep_view)

    def Clear_image(self) -> None:
        self._view.Clear_image()

    def Crop(self) -> QRectF | None:
        """표시 범위 - 제한하지 않았으면 None"""
        return self._view.Crop()

    def Set_crop(self, rect: tuple[int, int, int, int] | None) -> None:
        """표시 범위를 제한하고 그 범위에 맞춤 - 영상과 좌표는 그대로

        크기가 다른 영상으로 바꾸거나 영상을 비우면 해제

        Args:
            rect: 원본 픽셀의 `(x, y, w, h)` - None 이면 영상 전체
        """
        self._view.Set_crop(rect)

    def Source_size(self) -> tuple[int, int] | None:
        """현재 영상의 `(H, W)` - 없으면 None"""
        return self._view.Source_size()

    def Add_layer(self, item: QGraphicsItem, z: float) -> None:
        """영상 위에 층을 추가 - `z` 가 클수록 위, 영상은 0

        Raises:
            ValueError: 0 이하의 `z`
        """
        self._view.Add_layer(item, z)

    # ── 확대 ──────────────────────────────────────────────────────────────────
    def Is_fit(self) -> bool:
        return self._view.Is_fit()

    def Effective_zoom(self) -> float:
        """현재 배율 - 화면 px / 원본 px"""
        return self._view.Effective_zoom()

    def Set_zoom(self, zoom: float) -> None:
        """배율을 변경 - 0.02 ~ 64 로 제한"""
        self._view.Set_zoom(zoom)

    def Reset_zoom(self) -> None:
        """영상 전체 또는 표시 범위에 맞춤"""
        self._view.Reset_zoom()

    def Center_on(self, x: float, y: float) -> None:
        """원본 픽셀 `(x, y)` 를 화면 가운데로 이동"""
        self._view.centerOn(x, y)

    def Focus(self, x: int, y: int, w: int, h: int, pad: float) -> None:
        """원본 픽셀의 영역 `(x, y, w, h)` 를 화면 가운데로 이동

        영상 전체에 맞춘 상태이거나 영역이 화면보다 크면 배율도 영역에 맞춤

        Args:
            pad: 배율을 맞출 때의 여백 - 영역의 긴 변에 대한 비율, 사방에 적용
        """
        self._view.Focus(x, y, w, h, pad)
