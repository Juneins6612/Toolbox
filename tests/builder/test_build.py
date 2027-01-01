"""조립의 흐름 - yaml 을 `Meta` 로 읽어 `Fill` 로 창을 채움

입력 `tests/resource/builder/`
- `records.yaml` : popup 창 - `records`(표와 `Section` 의 탭), `detail`(`${file@...}`),
  `canvas`(메뉴, 자신의 style), link `pick`, 창의 style
- `pick.yaml` : `Pick_Popup` 의 배치 - 제목, `box` 아래 `columns`(Choices_Check)
- `detail.yaml` : `items` 하나 - `note`(qt_QLabel), `doc`(Tree_View)
- `main.yaml` : main 창 - 제목 없는 link `pick`, `body`(`${file@...}`)
- `order.yaml` : `host` -> `Probe_Host` -> `inner` -> `Probe_Leaf`
- `bad.yaml` : 실패 - key 가 경우의 이름, 값이 창 하나
- `missing_file.yaml` : 없는 파일을 `${file@...}` 로 가리킴
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QTabWidget, QWidget
from python_toolbox.runtime.meta.meta import Meta

from ui_toolbox.builder import Fill
from ui_toolbox.component import COMPONENTS, PAGES, Section, Table_View, Tree_View
from ui_toolbox.component._adapter import Adapter, Window_Adapter
from ui_toolbox.component.main import Main
from ui_toolbox.component.popup import Popup
from ui_toolbox.style import Space, Tokens

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"


class Pick_Popup(Popup):
    """`pick.yaml` 로 스스로 채우는 popup page"""

    def __init__(self, modal: bool = False, result: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(modal=modal, result=result, parent=parent)
        _meta = Meta()
        _meta.Load(_RESOURCE / "pick.yaml")
        Fill(self, _meta.Get())


PAGES["Pick_Popup"] = Pick_Popup


class Probe_Leaf(QWidget):
    """생성자가 받은 부모를 기록"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.born_parent = parent


COMPONENTS["Probe_Leaf"] = Probe_Leaf


class Probe_Adapter(Adapter):
    """배치할 때 자식이 이미 채워졌는지 기록"""

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        holder.seen.append((title, child.findChild(Probe_Leaf) is not None))


class Probe_Host(QWidget):
    """자신의 adapter 로 자식을 받는 부품"""

    ADAPTER = Probe_Adapter

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.seen: list[tuple[str, bool]] = []


COMPONENTS["Probe_Host"] = Probe_Host


class Probe_Window(QWidget):
    """`Main`, `Popup` 이 아닌 소비처의 창 - 창 자신이 본문"""

    class ADAPTER(Window_Adapter):
        @classmethod
        def Body(cls, window: QWidget) -> QWidget:
            return window

        @classmethod
        def Padding(cls, window: QWidget, body: QWidget) -> list[tuple[QWidget, str]]:
            return [(body, "page_padding")]


def _page(file: str, at: str = "", widget: QWidget | None = None, space: dict | None = None) -> QWidget:
    """yaml 을 읽어 `widget` 을 채움 - 없으면 빈 `Popup`"""
    _meta = Meta()
    _meta.Load(_RESOURCE / file)
    _w = Popup() if widget is None else widget
    Fill(_w, _meta.Get(at), space=space)
    return _w


def test_build_flow():
    _page_ = _page("records.yaml")

    # step : 창 - 제목, 본문의 배치
    assert _page_.windowTitle() == "Records", "root: window title"
    assert isinstance(_page_.body.layout().itemAt(0).widget(), QSplitter), "root: layout widget held in the body"

    # step : 묶음과 경로 - 속성으로 접근한 것과 경로로 찾은 것이 같은 객체
    _records = _page_.items.records
    assert isinstance(_records, QTabWidget) and _records.objectName() == "records", "names: layout widget itself"
    assert _page_.items.Find("records.list.table") is _records.items.list.items.table, "find: same object as names"
    assert isinstance(_page_.items.Find("records.list.table"), Table_View), "find: third segment"
    assert _page_.items.Find("canvas.size").text() == "same name as a Qt method", "names: no clash with Qt names"

    # step : 배치 - 탭의 이름, `QLayout` 의 인자, 구역의 제목
    assert [_records.tabText(_i) for _i in range(_records.count())] == ["list", "Side view"], "layout: tab text"
    assert _records.items.list.layout().spacing() == 3, "layout: QLayout constructor args"
    _side = _records.items.side
    assert isinstance(_side, Section) and _side.Title() == "Memo", "layout: section title"

    # step : 나눈 파일 - `${file@...}` 은 그것을 적은 파일의 폴더 기준
    assert _page_.items.Find("detail.note").text() == "detail", "file: note"
    assert isinstance(_page_.items.Find("detail.doc"), Tree_View), "file: doc"

    # step : `link` - `PAGES` 의 page 를 생성, 내용은 page 가 채움, 창으로 유지, 제목은 설정이 우선
    _pick = _page_.link.pick
    assert isinstance(_pick, Pick_Popup) and _pick.Is_blocking(), "link: page built with its args"
    assert _pick.isWindow() and _pick.parent() is _page_, "link: window under its node"
    assert _pick.items.Find("box.columns").Value() == [], "link: filled from its own yaml"
    assert _pick.windowTitle() == "Pick from records", "link: title over the page's own"

    # step : `action` - 메뉴 막대의 하위 메뉴, 우클릭 메뉴, 묶음
    _canvas = _page_.items.canvas
    _open = _canvas.action.open
    assert _open.text() == "Open" and _open.shortcut().toString() == "Ctrl+O", "action: title, args"
    assert _canvas.layout().menuBar() is not None, "action: menu bar"
    assert _canvas.contextMenuPolicy() == Qt.ContextMenuPolicy.ActionsContextMenu, "action: context policy"
    assert _canvas.action.export in _canvas.actions(), "action: attached to context"

    # step : style - 창과 style 이 있는 부품에만 적용, key 는 `#key` 로 변경
    assert "Table_View { font-size: 12px; }" in _page_.styleSheet(), "style: class name kept"
    assert "#records #table { color: red; }" in _page_.styleSheet(), "style: keys in a descendant selector"
    assert "#save { min-width: 80px; }" in _canvas.styleSheet(), "style: node style"
    assert "Table_View" in _canvas.styleSheet(), "style: inherits from above"
    assert "Table_View" not in _pick.styleSheet(), "style: no sheet from the parent build on a link page"
    assert _records.styleSheet() == "", "style: no sheet without own style"

    # step : main 창 - central widget 을 채움, 묶음과 제목은 창에
    _main = _page("main.yaml", widget=Main())
    assert _main.windowTitle() == "From file", "main: window title on the window"
    assert _main.items.Find("body.note").text() == "detail", "main: names on the window"
    assert _main.centralWidget().isAncestorOf(_main.items.body), "main: filled in the central widget"
    assert _main.link.pick.windowTitle() == "Pick columns", "main: link without title keeps the page's own"

    # step : 여백과 간격 - 기본 토큰, `args` 로 지정한 값은 유지
    assert _page_.layout().contentsMargins().left() == 6, "space: popup's own layout"
    assert _page_.body.layout().contentsMargins().left() == 0, "space: popup body"
    assert _main.centralWidget().layout().contentsMargins().left() == 6, "space: main central layout"
    assert _page_.items.detail.layout().spacing() == 4, "space: gap on a builder layout"
    assert _records.items.list.layout().spacing() == 3, "space: spacing in args kept"

    # step : 여백과 간격 - 변경한 토큰
    _wide = _page("records.yaml", space=Space(Tokens(page_padding=10, gap=9)))
    assert _wide.layout().contentsMargins().left() == 10, "space: page_padding from tokens"
    assert _wide.items.detail.layout().spacing() == 9, "space: gap from tokens"

    # step : 생성 순서 - 부모를 받으며 생성, 채운 다음 배치
    _probe = _page("order.yaml").items.Find("host.probe")
    _inner = _probe.items.inner
    assert _inner.items.leaf.born_parent is _inner, "order: parent known at construction"
    assert _probe.seen == [("inner", True)], "order: host gets a filled child"

    # step : 소비처의 창 - `Window_Adapter` 만 있으면 채울 수 있음
    _own = _page("main.yaml", widget=Probe_Window())
    assert _own.items.Find("body.note").text() == "detail", "window: filled by its adapter"
    assert _own.layout().contentsMargins().left() == 6, "window: padding by its adapter"


#: `bad.yaml` 의 경우 -> 예외
_BAD = {
    "layout_not_a_layout": TypeError, "component_under_root": ValueError, "unknown_field": TypeError,
    "unregistered": KeyError, "not_in_pyside": KeyError,
    "parent_in_args": ValueError, "constructor_args": TypeError,
    "names_method": KeyError, "leading_underscore": ValueError, "items_on_leaf": ValueError,
    "link_not_a_page": KeyError, "link_frame": KeyError,
    "duplicate_action": KeyError, "menu_bar_without_layout": TypeError,
    "selector_key_and_class": KeyError,
}


def test_build_fail_flow():
    # step : 창이 아닌 것 - 일반 위젯, 자식을 받는 부품
    for _widget in (QWidget(), Section()):
        with pytest.raises(TypeError, match="needs a window"):
            Fill(_widget, {})
            pytest.fail(f"window: {type(_widget).__name__}")

    # step : `bad.yaml` 의 경우마다 정해진 예외
    for _case, _error in _BAD.items():
        with pytest.raises(_error):
            _page("bad.yaml", _case)
            pytest.fail(f"{_case}: expected {_error.__name__}")

    # step : 없는 파일 - 읽을 때 실패
    with pytest.raises(FileNotFoundError):
        _page("missing_file.yaml")


def test_find_flow():
    _page_ = _page("records.yaml")

    # step : 실패 - 없는 key, `items` 가 없는 부품을 지나는 경로
    with pytest.raises(KeyError):
        _page_.items.Find("records.nothing")
    with pytest.raises(KeyError):
        _page_.items.Find("records.list.table.inner")

    # step : key 의 목록 - 추가한 순서, 직접 대입은 실패
    _names = _page_.items.records.items
    assert _names.Keys() == ["list", "side"], f"keys: in order {_names.Keys()}"
    with pytest.raises(AttributeError):
        _names.other = None
