"""yaml 의 style(`selector -> 속성 맵`)을 QSS 로 바꿔 위젯에 적용"""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtWidgets import QWidget

from ._make import Is_class

#: 단순 selector 의 앞에 오는 이름 - `Line[kind="thick"]` 의 `Line`
_NAME = re.compile(r"[^\W\d]\w*")


class Sheets:
    """한 번 채우는 동안 모은 style - 모든 key 를 안 다음 한꺼번에 적용

    Attributes:
        keys: 지금까지의 모든 key - selector 의 이름이 여기에 있으면 `#key` 로 바뀜
    """

    def __init__(self) -> None:
        self.keys: set[str] = set()
        self._sheets: list[tuple[QWidget, dict]] = []

    def Add(self, widget: QWidget, above: dict, own: dict, where: str, always: bool = False) -> dict:
        """위에서 받은 style 에 자신의 것을 병합하고 적용할 목록에 추가

        Args:
            above: 위에서 받은 style
            own: 자신의 style - 비면 목록에 추가하지 않음
            always: `own` 이 비어도 추가하는지

        Returns:
            아래로 넘길 style
        """
        _style = _Cascade(above, own, where) if own else above
        if own or always:
            self._sheets.append((widget, _style))
        return _style

    def Apply(self) -> None:
        """모은 style 을 위젯에 적용

        Raises:
            KeyError: key 이면서 클래스 이름인 selector
        """
        for _, _style in self._sheets:
            for _name in sorted(_Key_names(_style, self.keys)):
                if Is_class(_name):
                    raise KeyError(f"style selector {_name!r} is both a node key and a class name")
        for _widget, _style in self._sheets:
            _widget.setStyleSheet(_Sheet(_style, self.keys))


def _Cascade(up: dict, own: Any, where: str) -> dict:
    """위에서 받은 style 에 자신의 것을 속성마다 덮은 사본

    Raises:
        TypeError: selector -> 속성 맵이 아닌 `own`
    """
    if not isinstance(own, dict):
        raise TypeError(f"{where}.style: expected selector -> property map - got {type(own).__name__}")
    _out = {_s: dict(_p) for _s, _p in up.items()}
    for _sel, _props in own.items():
        if not isinstance(_sel, str) or not isinstance(_props, dict):
            raise TypeError(f"{where}.style.{_sel}: expected property map - got {_props!r}")
        _out[_sel] = {**_out.get(_sel, {}), **_props}
    return _out


def _split(text: str) -> list[str]:
    """selector -> `[단순 selector, 구분자, 단순 selector, ...]`

    구분자는 공백, `,`, `>`, `+`, `~` - `[]`, `()`, 따옴표 안에서는 제외
    """
    _out: list[str] = []
    _piece = ""
    _depth = 0
    _quote = ""
    for _ch in text:
        if _quote:
            _quote = "" if _ch == _quote else _quote
        elif _ch in "\"'":
            _quote = _ch
        elif _ch in "[(":
            _depth += 1
        elif _ch in "])":
            _depth -= 1
        elif _depth == 0 and (_ch.isspace() or _ch in ",>+~"):
            _out += [_piece, _ch]
            _piece = ""
            continue
        _piece += _ch
    _out.append(_piece)
    return _out


def _key_name(piece: str, keys: set[str]) -> str | None:
    """단순 selector 의 이름이 부품의 key 면 그 이름, 아니면 None"""
    _m = _NAME.match(piece)
    return _m.group() if _m is not None and _m.group() in keys else None


def _Key_names(style: dict, keys: set[str]) -> set[str]:
    """style 의 selector 에 쓰인 부품의 key"""
    return {_n for _sel in style for _p in _split(_sel)[::2] if (_n := _key_name(_p, keys)) is not None}


def _Sheet(style: dict, keys: set[str]) -> str:
    """style -> QSS - selector 의 key 는 `#key` 로 변경"""
    return "\n".join(
        f"{''.join(_p if _i % 2 else ('#' + _p if _key_name(_p, keys) else _p) for _i, _p in enumerate(_split(_sel)))}"
        f" {{ {' '.join(f'{_k}: {_v};' for _k, _v in _props.items())} }}"
        for _sel, _props in style.items())
