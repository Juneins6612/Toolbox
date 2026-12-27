"""자식을 받는 Qt 클래스의 adapter 와 그 표 `TABLE`

adapter 가 없는 Qt 위젯의 enum 값(텍스트 정렬 등)은 설정으로 지정 불가 - 소비처의 코드에서
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QBoxLayout,
    QFormLayout,
    QGridLayout,
    QLayout,
    QMenuBar,
    QSplitter,
    QTabWidget,
    QWidget,
)

from ..component._adapter import Adapter

#: 설정의 `align` 에 쓰는 단어 -> Qt 값
_ALIGN = {
    "left": Qt.AlignmentFlag.AlignLeft,
    "right": Qt.AlignmentFlag.AlignRight,
    "hcenter": Qt.AlignmentFlag.AlignHCenter,
    "top": Qt.AlignmentFlag.AlignTop,
    "bottom": Qt.AlignmentFlag.AlignBottom,
    "vcenter": Qt.AlignmentFlag.AlignVCenter,
    "center": Qt.AlignmentFlag.AlignCenter,
}

#: 설정의 `tabs` -> Qt 값
_TABS = {
    "top": QTabWidget.TabPosition.North,
    "bottom": QTabWidget.TabPosition.South,
    "left": QTabWidget.TabPosition.West,
    "right": QTabWidget.TabPosition.East,
}


def _align(text: Any) -> Qt.AlignmentFlag:
    """설정의 `align` -> Qt 값 - 여러 단어는 공백으로 구분

    Raises:
        TypeError: 문자열이 아닌 값
        ValueError: 빈 문자열, 모르는 단어
    """
    if not isinstance(text, str):
        raise TypeError(f"align must be text - got {text!r}")
    _words = text.split()
    _unknown = [_w for _w in _words if _w not in _ALIGN]
    if not _words or _unknown:
        raise ValueError(f"align {text!r} - known words {list(_ALIGN)}")
    _out = Qt.AlignmentFlag(0)
    for _w in _words:
        _out |= _ALIGN[_w]
    return _out


def _int(value: Any, name: str) -> int:
    """int 인지 검사하고 그대로 반환

    Raises:
        TypeError: int 가 아닌 값 - bool 도 금지
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer - got {value!r}")
    return value


class Layout_Adapter(Adapter):
    """Qt 배치의 공통 adapter - 배치를 넣은 빈 위젯을 부품으로 사용

    `QLayout` 은 위젯이 아님 - 이름, 숨기기, style 은 감싼 위젯에 적용
    """

    @classmethod
    def Make(cls, widget_cls: type, args: dict, own: dict, parent: QWidget | None) -> QWidget:
        _w = QWidget(parent)
        cls.Install(_w, widget_cls, args, own)
        return _w

    @classmethod
    def Install(cls, target: QWidget, widget_cls: type, args: dict, own: dict) -> QWidget:
        """이미 있는 위젯에 배치를 넣음 - 반환값은 `target` 그대로"""
        target.setLayout(widget_cls(**args))
        return target

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.layout().addWidget(child)

    @classmethod
    def Space(cls, holder: QWidget, edge: int, gap: int, args: dict) -> None:
        """배치의 여백과 간격을 설정

        Args:
            edge: 여백(px)
            gap: 간격(px)
            args: 설정의 생성자 인자 - 여기서 지정한 여백이나 간격은 유지
        """
        _lay = holder.layout()
        if "contentsMargins" not in args:
            _lay.setContentsMargins(edge, edge, edge, edge)
        if "spacing" not in args:
            _lay.setSpacing(gap)

    @classmethod
    def Menu_bar(cls, holder: QWidget) -> QMenuBar:
        _lay = holder.layout()
        _bar = _lay.menuBar()
        if _bar is None:
            _bar = QMenuBar()
            _lay.setMenuBar(_bar)
        return _bar


class Box_Adapter(Layout_Adapter):
    """세로, 가로 배치 - `place` 는 `stretch`, `align`"""

    PLACE = frozenset({"stretch", "align"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _stretch = _int(place.get("stretch", 0), "stretch")
        _flag = _align(place["align"]) if "align" in place else Qt.AlignmentFlag(0)
        holder.layout().addWidget(child, _stretch, _flag)

    @classmethod
    def Vertical(cls, holder: QWidget) -> bool:
        """세로 배치인지"""
        return holder.layout().direction() in (QBoxLayout.Direction.TopToBottom, QBoxLayout.Direction.BottomToTop)


class _Form_Adapter(Layout_Adapter):
    """form 배치 - `place` 의 `label` 은 행의 이름, 없으면 자식만 배치"""

    PLACE = frozenset({"label"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        if "label" not in place:
            holder.layout().addRow(child)
            return
        if not isinstance(place["label"], str):
            raise TypeError(f"label must be text - got {place['label']!r}")
        holder.layout().addRow(place["label"], child)


class _Grid_Adapter(Layout_Adapter):
    """grid 배치 - `place` 는 필수 `row`, `col`, 선택 `row_span`, `col_span`, `align`"""

    PLACE = frozenset({"row", "col", "row_span", "col_span", "align"})

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _lost = [_k for _k in ("row", "col") if _k not in place]
        if _lost:
            raise ValueError(f"grid place needs {_lost}")
        _flag = _align(place["align"]) if "align" in place else Qt.AlignmentFlag(0)
        holder.layout().addWidget(
            child,
            _int(place["row"], "row"),
            _int(place["col"], "col"),
            _int(place.get("row_span", 1), "row_span"),
            _int(place.get("col_span", 1), "col_span"),
            _flag,
        )


class Splitter_Adapter(Adapter):
    """splitter - 단순 인자는 `vertical`, `place` 는 `stretch`"""

    ARGS = {"vertical": False}
    PLACE = frozenset({"stretch"})

    @classmethod
    def Apply(cls, widget: QWidget, own: dict) -> None:
        if not isinstance(own["vertical"], bool):
            raise TypeError(f"vertical must be true or false - got {own['vertical']!r}")
        widget.setOrientation(Qt.Orientation.Vertical if own["vertical"] else Qt.Orientation.Horizontal)

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.addWidget(child)
        if "stretch" in place:
            holder.setStretchFactor(holder.count() - 1, _int(place["stretch"], "stretch"))

    @classmethod
    def Vertical(cls, holder: QWidget) -> bool:
        """세로 방향인지"""
        return holder.orientation() == Qt.Orientation.Vertical


class _Tab_Adapter(Adapter):
    """탭 - 단순 인자는 탭의 위치 `tabs`, `place` 는 `tooltip`

    탭의 이름은 자식의 `title`
    """

    ARGS = {"tabs": "top"}
    PLACE = frozenset({"tooltip"})

    @classmethod
    def Apply(cls, widget: QWidget, own: dict) -> None:
        if own["tabs"] not in _TABS:
            raise ValueError(f"tabs {own['tabs']!r} - known {list(_TABS)}")
        widget.setTabPosition(_TABS[own["tabs"]])

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        _at = holder.addTab(child, title)
        if "tooltip" in place:
            if not isinstance(place["tooltip"], str):
                raise TypeError(f"tooltip must be text - got {place['tooltip']!r}")
            holder.setTabToolTip(_at, place["tooltip"])


#: Qt 클래스 -> adapter - 하위 클래스는 MRO 에서 가장 가까운 것을 사용
TABLE: dict[type, type[Adapter]] = {
    QBoxLayout: Box_Adapter,
    QFormLayout: _Form_Adapter,
    QGridLayout: _Grid_Adapter,
    QLayout: Layout_Adapter,
    QSplitter: Splitter_Adapter,
    QTabWidget: _Tab_Adapter,
}
