"""래스터화의 흐름 - 닫힌 도형, 획, 영상 밖의 좌표

입력 파일 없음 - 기대값은 픽셀의 중심으로 포함 여부를 판정한 픽셀 수
"""

from __future__ import annotations

import numpy as np
import pytest

from ui_toolbox.component.editor.raster._ops import Rasterize


def test_rasterize_flow():
    # step : 사각형 - 경계 안의 픽셀만
    _rect = Rasterize(np.array([[10.0, 10.0], [30.0, 10.0], [30.0, 20.0], [10.0, 20.0]]), True, 0.0, (40, 40))
    _ys, _xs = np.nonzero(_rect)
    assert _rect.sum() == 200, f"rect: area {_rect.sum()} - expected 20 x 10"
    assert (_xs.min(), _xs.max(), _ys.min(), _ys.max()) == (10, 29, 10, 19), "rect: painted bounds"

    # step : 삼각형 - 중심이 `x + y < 10` 인 픽셀
    _tri = Rasterize(np.array([[0.0, 0.0], [10.0, 0.0], [0.0, 10.0]]), True, 0.0, (12, 12))
    assert _tri.sum() == 45, f"triangle: area {_tri.sum()}"

    # step : 점 하나인 획 - 반경 2 의 원
    _dot = Rasterize(np.array([[5.5, 5.5]]), False, 2.0, (12, 12))
    assert _dot.sum() == 13, f"dot stroke: area {_dot.sum()}"
    assert _dot[5, 5], "dot stroke: center pixel"

    # step : 반경 0 인 선 - 한 픽셀 폭
    _line = Rasterize(np.array([[2.0, 5.5], [9.0, 5.5]]), False, 0.0, (12, 12))
    assert set(np.nonzero(_line)[0]) == {5}, "radius 0 line: one row"

    # step : 반경이 있는 닫힌 도형 - 둘레까지 채움
    _thick = Rasterize(np.array([[10.0, 10.0], [30.0, 10.0], [30.0, 20.0], [10.0, 20.0]]), True, 2.0, (40, 40))
    assert _thick.sum() > _rect.sum() and _thick[_rect].all(), "closed + radius: covers inside, wider"

    # step : 영상 밖의 좌표 - 영상 안만 채움
    _edge = Rasterize(np.array([[-5.0, -5.0], [3.0, 3.0]]), False, 1.0, (4, 4))
    assert _edge.shape == (4, 4) and _edge[0, 0], "outside image: paints inside only"

    # step : 실패 - 빈 꼭짓점, 잘못된 모양, 음수인 반경
    for _v, _r in ((np.zeros((0, 2)), 1.0), (np.zeros((3, 3)), 1.0), (np.zeros((2, 2)), -1.0)):
        with pytest.raises(ValueError):
            Rasterize(_v, False, _r, (5, 5))
