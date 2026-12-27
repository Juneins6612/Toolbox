"""공통 style - 토큰(이름 -> 값의 dict)에서 palette, 공통 style, 배치의 여백과 간격을 생성"""

from __future__ import annotations

from typing import Any

from PySide6.QtGui import QColor, QPalette

#: 기본 토큰 - 색과 크기(px)
TOKENS: dict[str, Any] = {
    "bg": "#2d2d2d",        "fg": "#dcdcdc",
    "field_bg": "#1e1e1e",  "field_alt_bg": "#282828",
    "tip_bg": "#323232",    "control_bg": "#3c3c3c",
    "accent": "#2a82da",    "accent_fg": "#000000",
    "warn": "#ff5050",      "muted": "#888888",
    "surface": "#1a1a1a",   "border": "#333333",
    "disabled": "#666666",
    "page_padding": 6,      "box_padding": 0,
    "gap": 4,
}

#: 배치의 여백과 간격에 쓰는 토큰 - `QLayout` 에는 QSS 를 적용할 수 없음
_SPACE = ("page_padding", "box_padding", "gap")

#: `QPalette` 의 역할 -> 토큰 이름
_PALETTE: dict[str, str] = {
    "Window": "bg",           "WindowText": "fg",
    "Base": "field_bg",       "AlternateBase": "field_alt_bg",
    "ToolTipBase": "tip_bg",  "ToolTipText": "fg",
    "Text": "fg",             "Button": "control_bg",
    "ButtonText": "fg",       "BrightText": "warn",
    "Highlight": "accent",    "HighlightedText": "accent_fg",
}

#: 비활성 위젯의 `QPalette` 역할 -> 토큰 이름 - 없는 역할은 `_PALETTE` 와 같음
_PALETTE_DISABLED: dict[str, str] = {
    "WindowText": "disabled", "Text": "disabled", "ButtonText": "disabled",
}

#: 공통 style - selector -> 속성, 값의 `{이름}` 은 토큰으로 치환
_RULES: dict[str, dict[str, str]] = {
    "Readout": {"color": "{muted}"},
    'QSlider[empty="true"]::handle:horizontal': {"background": "{muted}"},
    "Raster_Editor QGraphicsView": {"background": "{surface}", "border": "1px solid {border}"},
}


def Tokens(**over: Any) -> dict[str, Any]:
    """기본 토큰에 `over` 를 덮은 사본

    Raises:
        KeyError: 모르는 토큰 이름
    """
    _unknown = sorted(set(over) - set(TOKENS))
    if _unknown:
        raise KeyError(f"unknown tokens {_unknown} - known {sorted(TOKENS)}")
    return {**TOKENS, **over}


def Palette(tokens: dict[str, Any]) -> QPalette:
    """토큰 -> `QPalette` - 앱에 한 번만 적용"""
    _p = QPalette()
    for _role, _name in _PALETTE.items():
        _p.setColor(getattr(QPalette.ColorRole, _role), QColor(tokens[_name]))
    for _role, _name in _PALETTE_DISABLED.items():
        _p.setColor(QPalette.ColorGroup.Disabled, getattr(QPalette.ColorRole, _role), QColor(tokens[_name]))
    return _p


def Base(tokens: dict[str, Any]) -> dict[str, dict[str, str]]:
    """토큰 -> 공통 style - selector -> 속성의 dict"""
    return {_sel: {_k: _v.format(**tokens) for _k, _v in _props.items()} for _sel, _props in _RULES.items()}


def Space(tokens: dict[str, Any]) -> dict[str, int]:
    """토큰 -> 배치의 여백과 간격 - 토큰 이름 -> px"""
    return {_name: tokens[_name] for _name in _SPACE}
