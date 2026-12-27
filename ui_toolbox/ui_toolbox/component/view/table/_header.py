"""table 의 열 폭 계산 - 비율로 나누는 열과 내용에 맞추는 열"""

from __future__ import annotations

from PySide6.QtWidgets import QHeaderView, QTreeView

from ._column import CONTENT

#: 열의 최소 폭(px)
_MIN_WIDTH = 20

#: 평균 비율인 열의 초기 폭(px) - `Fit_columns` 뒤에는 열 사이의 비율만 유지
_UNIT = 100


def Shown_columns(view: QTreeView) -> list[int]:
    """표시된 열의 번호 - 표의 순서"""
    return [_c for _c in range(view.model().columnCount()) if not view.isColumnHidden(_c)]


def Is_content(view: QTreeView, column: int) -> bool:
    """폭을 내용에 맞추는 열인지"""
    return view.header().sectionResizeMode(column) == QHeaderView.ResizeMode.ResizeToContents


def Size_columns(view: QTreeView, columns: list[dict]) -> None:
    """열 선언의 `width` 로 초기 폭을 설정 - 표의 폭에는 맞추지 않음

    - `width` 가 없는 열은 선언된 비율의 평균 - 모두 없으면 같은 폭
    - 숨긴 열도 설정 - 다시 표시할 때의 비율로 사용
    """
    _given = [_c["width"] for _c in columns if type(_c["width"]) is int]
    _mean = sum(_given) / len(_given) if _given else 1
    for _at, _c in enumerate(columns):
        if _c["width"] == CONTENT:
            view.header().setSectionResizeMode(_at, QHeaderView.ResizeMode.ResizeToContents)
            continue
        _weight = _c["width"] if _c["width"] is not None else _mean
        view.setColumnWidth(_at, max(_MIN_WIDTH, round(_weight / _mean * _UNIT)))


def Fit_columns(view: QTreeView) -> None:
    """표시된 열을 표의 폭에 맞춤

    - 내용에 맞추는 열을 뺀 폭을 나머지 열이 현재 폭의 비율로 나눔
    - 사용자가 조절한 폭도 비율로 유지
    - 반올림의 나머지는 마지막 열에
    """
    _visible = Shown_columns(view)
    _shown = [_c for _c in _visible if not Is_content(view, _c)]
    _total = view.viewport().width() - sum(view.columnWidth(_c) for _c in _visible if Is_content(view, _c))
    _now = [view.columnWidth(_c) for _c in _shown]
    if not _shown or _total <= 0 or sum(_now) <= 0:
        return
    _scale = _total / sum(_now)
    _used = 0
    for _c, _w in zip(_shown[:-1], _now[:-1]):
        _w = max(_MIN_WIDTH, round(_w * _scale))
        view.setColumnWidth(_c, _w)
        _used += _w
    view.setColumnWidth(_shown[-1], max(_MIN_WIDTH, _total - _used))
