"""공통 style 의 흐름 - 토큰에서 palette, 공통 style, 배치의 여백과 간격을 생성

입력 파일 없음
"""

from __future__ import annotations

import pytest
from PySide6.QtGui import QColor, QPalette

from ui_toolbox.style import TOKENS, Base, Palette, Space, Tokens


def test_style_flow():
    # step : 토큰 - 기본값에 덮음
    _t = Tokens(accent="#ff0000")
    assert _t["accent"] == "#ff0000" and _t["bg"] == TOKENS["bg"], "tokens: override on defaults"

    # step : palette - 역할마다 토큰의 색
    _p = Palette(_t)
    assert _p.color(QPalette.ColorRole.Highlight) == QColor("#ff0000"), "palette: Highlight from accent"
    assert _p.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText) == QColor(_t["disabled"]), "palette: disabled text"
    assert _p.color(QPalette.ColorGroup.Active, QPalette.ColorRole.ButtonText) == QColor(_t["fg"]), "palette: active text kept"

    # step : 공통 style - 값의 토큰을 치환
    _b = Base(_t)
    assert _b["Readout"] == {"color": TOKENS["muted"]}, "base: token filled"
    assert all("{" not in _v for _props in _b.values() for _v in _props.values()), "base: no unfilled token"

    # step : 여백과 간격 - 배치용 토큰 셋
    assert Space(Tokens(gap=9)) == {"page_padding": 6, "box_padding": 0, "gap": 9}, "space: from tokens"

    # step : 실패 - 모르는 토큰
    with pytest.raises(KeyError):
        Tokens(nope="#000")
