"""제목 줄의 흐름 - 제목, 구분선, 오른쪽 끝의 자식

입력 `tests/resource/component/head.yaml` : `box` 아래 `head`(굵은 선, 자식 `run`),
창의 style 로 선의 굵기를 변경
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QPushButton
from python_toolbox.runtime.meta.meta import Meta

from ui_toolbox.builder import Fill
from ui_toolbox.component.layout._head import Head
from ui_toolbox.component.layout._line import Line
from ui_toolbox.component.popup import Popup

_RESOURCE = Path(__file__).parents[2] / "resource" / "component" / "head.yaml"


def test_head_flow():
    # step : 생성 - 제목, 선의 종류
    _head = Head("Tools", line="dash")
    assert _head.Title() == "Tools", "build: title"
    _line = _head.findChild(Line)
    assert _line.kind == "dash", "build: line kind"
    assert Head().findChild(Line).kind == "thin", "build: default line"
    with pytest.raises(ValueError):
        Head(line="dotted")
        pytest.fail("build: unknown line kind")

    # step : 추가 - 선 뒤에 순서대로
    _a, _b = QPushButton("a"), QPushButton("b")
    _head.Add(_a)
    _head.Add(_b)
    _row = _head.layout()
    assert [_row.itemAt(_i).widget() for _i in range(_row.count())][-2:] == [_a, _b], "add: right end in order"

    # step : 설정 - 자식은 adapter 가 배치, 선의 style 은 QSS
    _meta = Meta()
    _meta.Load(_RESOURCE)
    _page = Popup()
    Fill(_page, _meta.Get())
    _page.show()
    _built = _page.items.Find("box.head")
    assert _built.items.run.text() == "Run", "config: child by adapter"
    assert _built.findChild(Line).line_width == 4, "config: line styled by QSS"
