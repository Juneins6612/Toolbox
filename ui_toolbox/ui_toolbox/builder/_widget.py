"""2단계 부품 - 선언 `Widget_Config` 로 만들어 준비된 자리에 넣음, 안쪽 부품까지 반복

접기는 여기서 처리 - adapter 는 접기를 모름
"""

from __future__ import annotations

from dataclasses import field

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QToolButton, QWidget
from python_toolbox.runtime.node.config import Config

from ..component._adapter import Adapter
from ..component.layout._section import Section
from ._make import Adapter_of, At, Find_at, Make
from ._menu import Action_Config, Add_actions, Check_actions
from ._qt import Box_Adapter, Layout_Adapter, Splitter_Adapter
from ._sheet import Sheets
from .names import Attach, Check_key

#: 높이 제한 없음 - Qt 의 `QWIDGETSIZE_MAX`, PySide6 버전에 따라 이름이 없어 값으로 지정
_MAX_H = 16_777_215

#: 접기에 쓰는 `place` 의 key
_FOLD_PLACE = frozenset({"fold", "folded"})


class Widget_Config(Config):
    """창 안에 놓는 부품 하나

    Attributes:
        object_type: 만들 클래스 - `COMPONENTS` 의 이름 또는 `qt_` 를 붙인 Qt 클래스, 필수
        title: 부모의 adapter 가 읽는 문자열(탭의 이름 등) - 없으면 key
        args: 생성자 인자 - Qt 클래스는 속성(`enabled` 등)도 가능, `parent` 는 금지
        place: 부모가 이 부품을 배치할 때 읽는 정보 - key 는 부모의 adapter 가 결정.
            `Section` 은 `fold` 로 접기 버튼, `folded` 로 접힌 채 시작 -
            부모가 세로 배치나 세로 splitter 일 때만
        items: 안쪽 부품 - 자식을 받는 부품만
        action: 추가할 자리(`menu` 메뉴 막대, `context` 우클릭 메뉴) -> 메뉴 - 자식을 받는 부품만
        style: selector -> 속성 맵 - 안쪽 부품에 이어짐, 부품의 key 도 selector 로 사용
    """

    object_type: str = ""
    title: str | None = None
    args: dict = field(default_factory=dict)
    place: dict = field(default_factory=dict)
    items: dict[str, Widget_Config] = field(default_factory=dict)
    action: dict[str, dict[str, Action_Config]] = field(default_factory=dict)
    style: dict = field(default_factory=dict)


def Check_items(items: dict[str, Widget_Config], where: str) -> None:
    """선언의 자료형 밖의 규칙 - 안쪽 부품까지

    Raises:
        ValueError: 잘못된 key, 빈 `object_type`, `Check_actions` 와 같음
    """
    for _key, _sub in items.items():
        Check_key(_key, f"{where}.items")
        _where = f"{where}.items.{_key}"
        if not _sub.object_type:
            raise ValueError(f"{_where}: no object_type")
        Check_items(_sub.items, _where)
        Check_actions(_sub.action, _where)


def Add_items(
    owner: QWidget, holder: QWidget, adapter: type[Adapter], items: dict[str, Widget_Config],
    style: dict, space: dict[str, int], sheets: Sheets, where: str
) -> None:
    """부품마다 부모를 주며 생성, 안쪽을 채운 다음 부모에 넣음 - 만든 부품은 `owner.items` 묶음에

    Args:
        owner: 묶음을 가지는 위젯
        holder: 자식을 받는 위젯 - 창이면 그 본문, 나머지는 `owner` 와 같음
        adapter: `holder` 의 adapter
        style: 위에서 받은 style
        space: 배치의 여백, 간격

    Raises:
        KeyError: 없는 이름, 중복된 key
        TypeError: 생성자가 받지 않는 인자, `place` 의 값의 자료형
        ValueError: 자식을 받지 않는 부품의 `items`, `action`, 잘못된 `place`
    """
    for _key, _sub in items.items():
        _where = f"{where}.items.{_key}"
        _cls = Find_at(_sub.object_type, _where)
        _own = Adapter_of(_cls)
        _child = Make(_cls, _sub.args, _where, holder)
        if _own is not None and issubclass(_own, Layout_Adapter):
            _own.Space(_child, space["box_padding"], space["gap"], _sub.args)
        owner.items.Put(_key, _child, _where)
        _child.setObjectName(_key)
        sheets.keys.add(_key)
        _style = sheets.Add(_child, style, _sub.style, _where)
        if _own is not None:
            Attach(_child, ("items", "action"), _where)
            Add_actions(_child, _child, _own, _sub.action, _where)
            Add_items(_child, _child, _own, _sub.items, _style, space, sheets, _where)
        elif _sub.items or _sub.action:
            raise ValueError(f"{_where}: items, action need a layout class - got {_sub.object_type!r}")
        _Put(holder, adapter, _child, _sub.title if _sub.title is not None else _key, _sub.place, _where)


def _fold_of(holder: QWidget, adapter: type[Adapter], child: QWidget, place: dict) -> bool | None:
    """처음에 접힌 상태인지 - `fold` 가 없으면 None

    Raises:
        TypeError: bool 이 아닌 `fold`, `folded`, `Section` 이 아닌 자식
        ValueError: `fold` 없는 `folded`, 세로 배치도 세로 splitter 도 아닌 부모
    """
    _fold, _folded = place.get("fold", False), place.get("folded", False)
    if not isinstance(_fold, bool) or not isinstance(_folded, bool):
        raise TypeError(f"fold, folded must be true or false - got {_fold!r}, {_folded!r}")
    if _folded and not _fold:
        raise ValueError("folded needs fold: true - no button to open it")
    if not _fold:
        return None
    if not isinstance(child, Section):
        raise TypeError(f"fold needs a Section child - got {type(child).__name__}")
    if not (issubclass(adapter, (Box_Adapter, Splitter_Adapter)) and adapter.Vertical(holder)):
        raise ValueError("fold needs a vertical box or splitter parent")
    return _folded


def _fold_button(section: Section, folded: bool) -> None:
    """제목 앞에 접기 버튼을 추가하고 처음 상태를 적용"""
    _button = QToolButton()
    _button.setCheckable(True)
    _button.setAutoRaise(True)

    def _arrow(now: bool) -> None:
        _button.setArrowType(Qt.ArrowType.RightArrow if now else Qt.ArrowType.DownArrow)
        _button.setChecked(now)

    section.Lead(_button)
    section.folded.connect(_arrow)
    _button.toggled.connect(section.Set_folded)
    _arrow(folded)
    section.Set_folded(folded)


def _fit(splitter: QSplitter, section: Section, folded: bool, last: dict[str, int]) -> None:
    """splitter 안의 구역을 접거나 펼 때 크기를 다시 분배

    - 접기 : 제목 줄의 높이로 고정, 남은 높이는 다음 구역에 - 없으면 앞 구역에
    - 펴기 : 접기 전의 높이로 복원 - 처음부터 접혀 있었으면 `sizeHint` 의 높이
    - 펼 때 부족한 높이는 가장 큰 구역에서 가져옴

    Args:
        folded: 접는지
        last: 접기 전의 높이를 보관하는 dict - key 는 `size`
    """
    _at = splitter.indexOf(section)
    _sizes = splitter.sizes()
    _others = [_i for _i in range(len(_sizes)) if _i != _at]
    if folded:
        _head = section.Head_height()
        last["size"] = _sizes[_at]
        section.setMaximumHeight(_head)
        if _others:
            _to = next((_i for _i in _others if _i > _at), _others[-1])
            _sizes[_to] += max(_sizes[_at] - _head, 0)
        _sizes[_at] = _head
    else:
        section.setMaximumHeight(_MAX_H)
        _want = last.pop("size", section.sizeHint().height())
        if _others:
            _from = max(_others, key=lambda _i: _sizes[_i])
            _take = min(max(_want - _sizes[_at], 0), _sizes[_from])
            _sizes[_from] -= _take
            _sizes[_at] += _take
    splitter.setSizes(_sizes)


def _fold(holder: QWidget, section: Section, folded: bool) -> None:
    """배치된 `Section` 에 접기를 추가 - splitter 에서만 크기를 직접 분배"""
    _fold_button(section, folded)
    if not isinstance(holder, QSplitter):
        return
    if folded:   # 표시하기 전이라 분배할 크기가 없음 - 높이만 고정
        section.setMaximumHeight(section.Head_height())
    _last: dict[str, int] = {}
    # `_fold_button` 보다 뒤에 연결 - 처음 상태를 적용할 때 `_fit` 이 호출되지 않아야 함
    section.folded.connect(lambda _now: _fit(holder, section, _now, _last))


def _Put(holder: QWidget, adapter: type[Adapter], child: QWidget, title: str, place: dict, where: str) -> None:
    """자식 하나를 `holder` 에 배치 - 접기 외의 `place` 는 adapter 에 전달

    Raises:
        ValueError: 모르는 `place` 의 key, `place` 의 잘못된 값
        TypeError: `place` 의 값의 자료형
    """
    _rest = {_k: _v for _k, _v in place.items() if _k not in _FOLD_PLACE}
    _unknown = sorted(set(_rest) - adapter.PLACE)
    if _unknown:
        raise ValueError(f"{where}.place: unknown keys {_unknown} - known {sorted(adapter.PLACE | _FOLD_PLACE)}")
    with At(f"{where}.place"):
        _folded = _fold_of(holder, adapter, child, place)
        adapter.Add(holder, child, title, _rest)
        if _folded is not None:
            _fold(holder, child, _folded)
