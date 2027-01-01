"""1단계 창 - 이미 만들어진 창을 받아 선언 `Window_Config` 대로 채울 자리를 준비, 딸린 popup 을 만듦

창의 종류를 모름 - 본문과 여백은 그 창의 `Window_Adapter` 가 앎
"""

from __future__ import annotations

from dataclasses import field

from PySide6.QtWidgets import QVBoxLayout, QWidget
from python_toolbox.runtime.node.config import Config

from ..component._adapter import Adapter, Window_Adapter
from ._make import Adapter_of, At, Find_at, Find_page, Make, Split
from ._menu import Action_Config, Check_actions
from ._qt import Layout_Adapter
from ._sheet import Sheets
from ._widget import Check_items, Widget_Config
from .names import Check_key

#: 오류 메시지에 적는 창의 위치 - 안쪽은 `root.items.<key>`
ROOT = "root"


class Link_Config(Config):
    """창에 딸린 popup 하나 - 안쪽은 그 popup page 가 스스로 채움

    창을 채울 때 한 번 생성 - 다시 열어도 같은 객체

    Attributes:
        object_type: `PAGES` 의 이름, 필수
        title: popup page 가 정한 창 제목 대신 쓸 제목
        args: 생성자 인자
    """

    object_type: str = ""
    title: str | None = None
    args: dict = field(default_factory=dict)


class Window_Config(Config):
    """창 하나 - 클래스와 생성자 인자는 창을 만드는 소비처가 정함

    Attributes:
        title: 창 제목
        layout: 본문의 배치 - `items` 의 `object_type` 과 같은 이름, 자식을 받는 것만
        items: 본문에 놓는 부품 - 자식을 받는 부품만
        link: 딸린 popup
        action: 추가할 자리(`menu` 메뉴 막대, `context` 우클릭 메뉴) -> 메뉴
        style: selector -> 속성 맵
    """

    title: str | None = None
    layout: str = ""
    items: dict[str, Widget_Config] = field(default_factory=dict)
    link: dict[str, Link_Config] = field(default_factory=dict)
    action: dict[str, dict[str, Action_Config]] = field(default_factory=dict)
    style: dict = field(default_factory=dict)


def Check_window(config: Window_Config) -> None:
    """선언의 자료형 밖의 규칙 - 안쪽 부품, popup 까지

    Raises:
        ValueError: 잘못된 key, 빈 `object_type`, `layout` 없는 `items`, `action`,
            `Check_actions` 와 같음
    """
    if (config.items or config.action) and not config.layout:
        raise ValueError(f"{ROOT}: items, action need a layout")
    Check_items(config.items, ROOT)
    Check_actions(config.action, ROOT)
    for _key, _link in config.link.items():
        Check_key(_key, f"{ROOT}.link")
        if not _link.object_type:
            raise ValueError(f"{ROOT}.link.{_key}: no object_type")


def Open(window: QWidget, config: Window_Config, space: dict[str, int]) -> tuple[QWidget, type[Adapter]]:
    """본문에 `layout` 을 넣고 여백과 창 제목을 정함

    Returns:
        (부품을 받을 위젯, 그 adapter)

    Raises:
        TypeError: 창이 아닌 `window`, 자식을 받지 않는 `layout`
        ValueError: 자식을 받지 않는 부품이 본문에 바로 놓임
        KeyError: 없는 이름
    """
    _own = Adapter_of(type(window))
    if _own is None or not issubclass(_own, Window_Adapter):
        raise TypeError(f"{ROOT}: needs a window with a Window_Adapter - got a {type(window).__name__}")
    for _key, _sub in config.items.items():
        _where = f"{ROOT}.items.{_key}"
        if Adapter_of(Find_at(_sub.object_type, _where)) is None:
            raise ValueError(f"{_where}: root items must be containers - got {_sub.object_type!r}")
    _body = _own.Body(window)
    _holder, _adapter = (_Install(_body, config.layout) if config.layout else (_body, Adapter))
    for _widget, _padding in _own.Padding(window, _body):
        if _widget.layout() is not None:
            Layout_Adapter.Space(_widget, space[_padding], space["gap"], {})
    if config.title:
        window.setWindowTitle(config.title)
    return _holder, _adapter


def _Install(body: QWidget, layout: str) -> tuple[QWidget, type[Adapter]]:
    """본문에 `layout` 을 넣음 - Qt 배치는 본문에 바로, 나머지는 여백 없는 세로 배치 안에"""
    _where = f"{ROOT}.layout"
    _cls = Find_at(layout, _where)
    _adapter = Adapter_of(_cls)
    if _adapter is None:
        raise TypeError(f"{_where}: class must hold children - got {_cls.__name__}")
    if issubclass(_adapter, Layout_Adapter):
        _rest, _own = Split(_adapter, {}, _where)
        with At(f"{_where}: cannot build {_cls.__name__}", build=True):
            return _adapter.Install(body, _cls, _rest, _own), _adapter
    _box = QVBoxLayout(body)
    _box.setContentsMargins(0, 0, 0, 0)
    _holder = Make(_cls, {}, _where, body)
    _box.addWidget(_holder)
    return _holder, _adapter


def Add_links(window: QWidget, links: dict[str, Link_Config], sheets: Sheets) -> None:
    """딸린 popup 을 만들어 `window.link` 묶음에 추가 - 창의 배치에는 놓이지 않음

    Raises:
        KeyError: `PAGES` 에 없는 이름, 중복된 key
        TypeError: 생성자가 받지 않는 인자
    """
    for _key, _link in links.items():
        _where = f"{ROOT}.link.{_key}"
        _popup = Make(Find_page(_link.object_type, _where), _link.args, _where, None)
        _popup.setParent(window, _popup.windowFlags())  # 창으로 유지 - 부모의 배치에 놓이지 않게
        _popup.setObjectName(_key)
        window.link.Put(_key, _popup, _where)
        sheets.keys.add(_key)
        if _link.title is not None:
            _popup.setWindowTitle(_link.title)
