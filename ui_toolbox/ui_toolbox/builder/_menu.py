"""메뉴 - 선언 `Action_Config` 를 메뉴 막대, 우클릭 메뉴로"""

from __future__ import annotations

from dataclasses import field

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QWidget
from python_toolbox.runtime.node.config import Config

from ..component._adapter import Adapter
from ._make import At
from .names import Check_key

#: 메뉴를 추가할 자리 - 메뉴 막대, 우클릭 메뉴
_PLACES = ("menu", "context")


class Action_Config(Config):
    """메뉴의 한 줄 - `items` 가 있으면 하위 메뉴

    만든 `QAction` 은 하위 메뉴의 것도 `action` 묶음에 바로 - `page.action.open`

    Attributes:
        title: 표시할 문자열 - 없으면 key
        args: `QAction` 의 생성자 인자 - 하위 메뉴에는 금지
        items: 하위 메뉴
    """

    title: str | None = None
    args: dict = field(default_factory=dict)
    items: dict[str, Action_Config] = field(default_factory=dict)


def Check_actions(actions: dict[str, dict[str, Action_Config]], where: str) -> None:
    """선언의 자료형 밖의 규칙

    Raises:
        ValueError: 모르는 자리, 잘못된 key, 하위 메뉴의 `args`
    """
    for _place, _tree in actions.items():
        if _place not in _PLACES:
            raise ValueError(f"{where}.action: unknown place {_place!r} - known {list(_PLACES)}")
        _Check_tree(_tree, f"{where}.action.{_place}")


def _Check_tree(tree: dict[str, Action_Config], where: str) -> None:
    for _key, _sub in tree.items():
        Check_key(_key, where)
        if _sub.items:
            if _sub.args:
                raise ValueError(f"{where}.{_key}: a submenu takes no args")
            _Check_tree(_sub.items, f"{where}.{_key}.items")


def Add_actions(
    owner: QWidget, holder: QWidget, adapter: type[Adapter], actions: dict[str, dict[str, Action_Config]], where: str
) -> None:
    """메뉴를 만들어 추가 - 만든 `QAction` 은 `owner.action` 묶음에

    Args:
        owner: 메뉴를 가지는 위젯
        holder: `owner` 의 자식을 받는 위젯 - 메뉴 막대의 자리
        adapter: `holder` 의 adapter

    Raises:
        TypeError: 메뉴 막대의 자리가 없는 `holder`, `QAction` 이 받지 않는 인자
        KeyError: 중복된 key - `owner` 의 모든 메뉴와 하위 메뉴에서 하나만 허용
    """
    for _place, _tree in actions.items():
        _where = f"{where}.action.{_place}"
        if _place == "menu":
            with At(_where):
                _host: QWidget = adapter.Menu_bar(holder)
        else:
            owner.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
            _host = owner
        _Fill_menu(owner, _host, _tree, _where)


def _Fill_menu(owner: QWidget, host: QWidget, tree: dict[str, Action_Config], where: str) -> None:
    for _key, _sub in tree.items():
        _where = f"{where}.{_key}"
        _title = _sub.title if _sub.title is not None else _key
        if _sub.items:
            _menu = QMenu(_title, owner)
            _menu.setObjectName(_key)
            host.addAction(_menu.menuAction())
            _Fill_menu(owner, _menu, _sub.items, f"{_where}.items")
            continue
        with At(f"{_where}: cannot build QAction({_sub.args})", build=True):
            _action = QAction(_title, owner, **_sub.args)
        owner.action.Put(_key, _action, f"{_where} (one per node across places and submenus)")
        _action.setObjectName(_key)
        host.addAction(_action)
