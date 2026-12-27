"""꼭짓점의 래스터화 - 편집 신호를 받는 쪽도 이 함수를 써야 미리보기와 결과가 같음

- numpy 만 사용 - Qt 를 모름
- 좌표는 실수 - 픽셀 `(x, y)` 의 범위는 `[x, x + 1) x [y, y + 1)`
- 픽셀의 포함 여부는 중심 `(x + 0.5, y + 0.5)` 으로 판정
"""

from __future__ import annotations

import numpy as np


def _fill(v: np.ndarray, mask: np.ndarray) -> None:
    """닫힌 도형 `v` 의 내부를 `mask` 에 채움 - even-odd rule 의 scanline 방식"""
    _h, _w = mask.shape
    _a, _b = v, np.roll(v, -1, axis=0)                 # 변 a -> b
    _lo = max(0, int(np.floor(v[:, 1].min() - 0.5)))
    _hi = min(_h, int(np.ceil(v[:, 1].max() + 0.5)))
    for _y in range(_lo, _hi):
        _c = _y + 0.5
        # 반열린 구간 `[min, max)` - 두 변이 만나는 꼭짓점의 중복 방지
        _hit = (np.minimum(_a[:, 1], _b[:, 1]) <= _c) & (_c < np.maximum(_a[:, 1], _b[:, 1]))
        if not _hit.any():
            continue
        _ea, _eb = _a[_hit], _b[_hit]
        _xs = np.sort(_ea[:, 0] + (_c - _ea[:, 1]) * (_eb[:, 0] - _ea[:, 0]) / (_eb[:, 1] - _ea[:, 1]))
        for _x0, _x1 in zip(_xs[0::2], _xs[1::2]):
            # 중심 `x + 0.5` 가 `[x0, x1)` 안인 픽셀
            _s = max(0, int(np.ceil(_x0 - 0.5)))
            _e = min(_w, int(np.ceil(_x1 - 0.5)))
            if _e > _s:
                mask[_y, _s:_e] = True


def _stroke(v: np.ndarray, radius: float, mask: np.ndarray) -> None:
    """경로 `v` 와의 거리가 `radius` 이하인 픽셀을 `mask` 에 채움

    계산은 선분마다 그 bounding box 안에서만
    """
    _h, _w = mask.shape
    _segs = [(v[0], v[0])] if len(v) == 1 else list(zip(v[:-1], v[1:]))
    for _p, _q in _segs:
        _x0 = max(0, int(np.floor(min(_p[0], _q[0]) - radius)))
        _x1 = min(_w, int(np.ceil(max(_p[0], _q[0]) + radius)) + 1)
        _y0 = max(0, int(np.floor(min(_p[1], _q[1]) - radius)))
        _y1 = min(_h, int(np.ceil(max(_p[1], _q[1]) + radius)) + 1)
        if _x1 <= _x0 or _y1 <= _y0:
            continue
        _gx, _gy = np.meshgrid(np.arange(_x0, _x1) + 0.5, np.arange(_y0, _y1) + 0.5)
        _d = _q - _p
        _len2 = float(_d @ _d)
        _t = 0.0 if _len2 == 0 else np.clip(((_gx - _p[0]) * _d[0] + (_gy - _p[1]) * _d[1]) / _len2, 0, 1)
        _dist2 = (_gx - (_p[0] + _t * _d[0])) ** 2 + (_gy - (_p[1] + _t * _d[1])) ** 2
        mask[_y0:_y1, _x0:_x1] |= _dist2 <= radius * radius


def Rasterize(vertices: np.ndarray, closed: bool, radius: float,
              shape: tuple[int, int]) -> np.ndarray:
    """꼭짓점을 mask 로 변환

    Args:
        vertices: 원본 픽셀의 `(x, y)` - `(N, 2)`
        closed: 닫힌 도형인지 - 셋 이상이면 내부를 채움
        radius: 선의 반경(px) - `0` 이면 열린 경로는 한 픽셀 폭, 닫힌 도형은 내부만
        shape: 영상의 `(H, W)`

    Returns:
        `(H, W)` 의 bool 배열

    Raises:
        ValueError: `(N, 2)` 가 아니거나 빈 `vertices`, 음수인 `radius`
    """
    _v = np.asarray(vertices, dtype=float)
    if _v.ndim != 2 or _v.shape[1] != 2 or len(_v) == 0:
        raise ValueError(f"vertices must be (N, 2) - got shape {_v.shape}")
    if radius < 0:
        raise ValueError(f"radius must be >= 0 - got {radius}")
    _mask = np.zeros(shape, bool)
    if closed and len(_v) >= 3:
        _fill(_v, _mask)
        if radius == 0:
            return _mask
        _stroke(np.vstack([_v, _v[:1]]), radius, _mask)
        return _mask
    _stroke(_v, radius if radius > 0 else 0.5, _mask)
    return _mask
