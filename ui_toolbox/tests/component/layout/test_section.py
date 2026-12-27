"""구역의 흐름 - 제목 줄과 본문에 추가, 본문 숨기기, `place` 의 `slot`

접기 버튼과 크기 분배는 `tests/builder/test_place.py`

입력 `tests/resource/component/section.yaml` : key 가 경우의 이름, 값이 창 하나 -
`slot`(제목 줄의 `run`, 본문의 `text`), `unknown_slot`
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from python_toolbox.runtime.meta.meta import Meta

from ui_toolbox.builder import Fill
from ui_toolbox.component.layout._section import Section
from ui_toolbox.component.popup import Popup

_RESOURCE = Path(__file__).parents[2] / "resource" / "component" / "section.yaml"


def _page(case: str) -> QWidget:
    """`section.yaml` 의 경우 하나로 빈 `Popup` 을 채움"""
    _meta = Meta()
    _meta.Load(_RESOURCE)
    _w = Popup()
    Fill(_w, _meta.Get(case))
    return _w


def test_section_flow():
    # step : 생성 - 제목, 툴팁, 본문은 표시된 상태
    _s = Section("Tools", tooltip="tip")
    assert _s.Title() == "Tools" and _s.toolTip() == "tip", "build: title, tooltip"
    assert not _s.Is_folded() and _s.Head_height() > 0, "build: open, head height"
    with pytest.raises(TypeError):
        Section(tooltip=1)
        pytest.fail("build: tooltip not text")

    # step : 추가 - 제목 줄의 앞, 제목 줄의 끝, 본문
    _lead, _button, _body = QPushButton("<"), QPushButton("run"), QLabel("body")
    _s.Lead(_lead)
    _s.Add(_button)
    _s.Add_body(_body)
    _row = _s.layout().itemAt(0).layout()
    assert _row.itemAt(0).widget() is _lead and _row.itemAt(_row.count() - 1).widget() is _button, "add: lead, tail"
    _s.show()
    assert _body.isVisible(), "add: body shown"

    # step : 접기 - 본문만 숨김, 상태가 바뀔 때만 신호
    _got: list = []
    _s.folded.connect(_got.append)
    _s.Set_folded(True)
    _s.Set_folded(True)
    assert _got == [True] and _s.Is_folded(), "fold: one signal"
    assert not _body.isVisible() and _button.isVisible(), "fold: body hidden, head shown"
    _s.Set_folded(False)
    assert _got == [True, False] and _body.isVisible(), "unfold: shown again"

    # step : 설정 - `slot` 이 `head` 면 제목 줄, 없으면 본문
    _root = _page("slot")                          # 참조가 없으면 Qt 객체가 삭제됨
    _built = _root.items.Find("box.sec")
    _built_row = _built.layout().itemAt(0).layout()
    assert _built_row.itemAt(_built_row.count() - 1).widget() is _built.items.run, "config: slot head"
    assert _built.items.text.parent() is not _built, "config: body child under the lower area"
    with pytest.raises(ValueError):
        _page("unknown_slot")
        pytest.fail("config: unknown slot")
