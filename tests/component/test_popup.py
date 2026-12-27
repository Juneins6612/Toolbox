"""popup 의 흐름 - `modal`, `result` 에 따른 표시와 확인 / 취소 줄, 처음 크기

입력 파일 없음
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QDialogButtonBox

from ui_toolbox.component.popup import Popup


def test_popup_flow():
    # step : `result` 없음 - 버튼 줄 없음, 부모를 막지 않음
    _plain = Popup()
    assert not _plain.Is_blocking(), "no result: not blocking"
    assert _plain.findChild(QDialogButtonBox) is None, "no result: no button row"
    _plain.open()
    assert _plain.isVisible(), "no result: open() shows"
    _plain.close()

    # step : `result` 있음 - 확인을 누르면 `accepted`
    _ask = Popup(modal=True, result=True)
    _row = _ask.findChild(QDialogButtonBox)
    assert _row is not None and _ask.Is_blocking(), "result: button row, blocking"
    _got: list = []
    _ask.accepted.connect(lambda: _got.append("ok"))
    _row.button(QDialogButtonBox.StandardButton.Ok).click()
    assert _got == ["ok"], "result: Ok -> accepted"
    assert _ask.layout().itemAt(0).widget() is _ask.body, "result: body above the button row"

    # step : 처음 크기
    _sized = Popup(size=[300, 200])
    assert (_sized.width(), _sized.height()) == (300, 200), "size: initial size"

    # step : 실패 - bool 이 아닌 `modal`, 원소가 둘이 아닌 `size`
    with pytest.raises(TypeError):
        Popup(modal=1)
    with pytest.raises(ValueError):
        Popup(size=[300])
