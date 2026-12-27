"""배치의 흐름 - 자식을 받는 Qt 클래스마다 단순 인자와 `place`, `Section` 의 접기

입력 `tests/resource/builder/place.yaml`
- key 가 경우의 이름, 값이 창 하나
- 대부분 `box` 하나와 그 안의 `child` 하나
- `split_fold` 만 `split` 아래 `Section` 둘 - `top`, 접을 수 있는 `low`
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTabWidget, QToolButton, QWidget
from python_toolbox.runtime.meta.meta import Meta

from ui_toolbox.builder import Fill
from ui_toolbox.component.popup import Popup

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"

#: 만든 창 - 참조가 없으면 Qt 객체가 삭제되어 테스트 동안 보관
_KEPT: list[QWidget] = []


def _page(case: str) -> QWidget:
    """`place.yaml` 의 경우 하나로 빈 `Popup` 을 채움"""
    _meta = Meta()
    _meta.Load(_RESOURCE / "place.yaml")
    _w = Popup()
    Fill(_w, _meta.Get(case))
    _KEPT.append(_w)
    return _w


def _box(case: str) -> QWidget:
    return _page(case).items.box


def _bad(case: str, error: type) -> None:
    with pytest.raises(error):
        _page(case)
        pytest.fail(f"{case}: expected {error.__name__}")


def test_place_flow():
    # step : 세로 배치 - `stretch`, `align`
    _lay = _box("box").layout()
    assert _lay.stretch(0) == 2, "box: stretch"
    assert _lay.itemAt(0).alignment() == Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, "box: align words"
    _bad("box_unknown_word", ValueError)
    _bad("box_stretch_type", TypeError)
    _bad("box_unknown_key", ValueError)

    # step : form 배치 - `label` 이 있는 행
    _form = _box("form").layout()
    assert _form.rowCount() == 1 and _form.labelForField(_form.itemAt(0, _form.ItemRole.FieldRole).widget()).text() == "Name", (
        "form: label row"
    )

    # step : grid 배치 - `row`, `col` 은 필수
    assert _box("grid").layout().getItemPosition(0) == (1, 2, 1, 2), "grid: row, col, spans"
    _bad("grid_col_missing", ValueError)

    # step : splitter - `vertical`, `stretch`
    _split = _box("splitter")
    assert _split.orientation() == Qt.Orientation.Vertical, "splitter: vertical"
    assert _split.widget(0).sizePolicy().verticalStretch() == 3, "splitter: stretch"
    assert _box("splitter_default").orientation() == Qt.Orientation.Horizontal, "splitter: default"
    _bad("splitter_vertical_type", TypeError)

    # step : 탭 - 위치, 이름, 툴팁
    _tabs = _box("tabs")
    assert _tabs.tabPosition() == QTabWidget.TabPosition.West, "tabs: position"
    assert (_tabs.tabText(0), _tabs.tabToolTip(0)) == ("A", "t"), "tabs: title, tooltip"
    _bad("tabs_unknown_position", ValueError)

    # step : 세로 배치의 접기 - 제목 줄에 버튼, 처음에 접힌 상태, 클릭하면 펴짐
    _sec = _box("fold").items.child
    _button = _sec.findChild(QToolButton)
    assert _button is not None and _sec.Is_folded() and _button.isChecked(), "box fold: button, folded at start"
    _button.click()
    assert not _sec.Is_folded() and _button.arrowType() == Qt.ArrowType.DownArrow, "box fold: click opens"
    _bad("fold_not_section", TypeError)
    _bad("fold_folded_alone", ValueError)
    _bad("fold_horizontal", ValueError)
    _bad("fold_type", TypeError)

    # step : 세로 splitter 의 접기 - 제목 줄의 높이로 줄고 남은 높이는 옆 구역에, 펴면 복원
    _page_ = _page("split_fold")
    _page_.resize(200, 400)
    _page_.show()
    _split = _page_.items.split
    _low = _split.items.low
    _before = _split.sizes()
    _low.Set_folded(True)
    _folded = _split.sizes()
    assert _folded[1] == _low.Head_height(), "splitter fold: head height"
    assert _folded[0] == _before[0] + _before[1] - _low.Head_height(), "splitter fold: spare to sibling"
    _low.Set_folded(False)
    assert _split.sizes() == _before, "splitter unfold: back to the size before"

    # step : `place` 를 쓸 수 없는 곳 - 창, `link`
    _bad("root_place", TypeError)
    _bad("link_place", TypeError)
