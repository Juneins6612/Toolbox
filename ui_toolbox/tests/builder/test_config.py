"""선언의 흐름 - yaml 을 읽은 dict 로 `Window_Config` 를 만들고 규칙을 검사

입력 `tests/resource/builder/`
- `config.yaml` : 창 하나 - 제목, layout, style, link `pick`, menu, `list`(표), `detail`(`${file@...}`)
- `detail.yaml` : `items` 하나 - `note`(qt_QLabel), `doc`(Tree_View)
- `config_bad.yaml` : 실패 - key 가 경우의 이름, 값이 창 하나
- `missing_file.yaml` : 없는 파일을 `${file@...}` 로 가리킴
"""

from __future__ import annotations

from pathlib import Path

import pytest
from python_toolbox.runtime.meta.meta import Meta

from ui_toolbox.builder._menu import Action_Config
from ui_toolbox.builder._widget import Widget_Config
from ui_toolbox.builder._window import Check_window, Link_Config, Window_Config

_RESOURCE = Path(__file__).parents[1] / "resource" / "builder"


def _Declared(file: str, at: str = "") -> Window_Config:
    """yaml 을 읽어 창의 선언으로 만들고 검사"""
    _meta = Meta()
    _meta.Load(_RESOURCE / file)
    _config = Window_Config(**_meta.Get(at))
    Check_window(_config)
    return _config


#: `config_bad.yaml` 의 경우 -> 예외, 메시지의 일부
_BAD = {
    # 선언에 없는 field, 자료형 - `Config` 가 거절
    "window_object_type": (TypeError, "'object_type'"),
    "window_place": (TypeError, "'place'"),
    "unknown_field": (TypeError, "'size'"),
    "title_type": (TypeError, "title: expected str"),
    "args_type": (TypeError, "items.a: args: expected dict"),
    "item_layout": (TypeError, "items.a: .*'layout'"),
    "item_link": (TypeError, "items.a: .*'link'"),
    "link_items": (TypeError, "link.a: .*'items'"),
    "action_unknown_field": (TypeError, "action.menu.a: .*'size'"),
    # 나머지 규칙
    "items_without_layout": (ValueError, "need a layout"),
    "no_object_type": (ValueError, "root.items.a: no object_type"),
    "inner_no_object_type": (ValueError, "root.items.a.items.b: no object_type"),
    "link_no_object_type": (ValueError, "root.link.a: no object_type"),
    "leading_underscore": (ValueError, "root.items: key must be"),
    "link_key": (ValueError, "root.link: key must be"),
    "unknown_place": (ValueError, "root.action: unknown place 'tool'"),
    "submenu_args": (ValueError, "root.action.menu.a: a submenu")
}


def test_config() -> None:
    # step : 창 - 적은 값은 그대로, 나머지는 빈 값
    _window = _Declared("config.yaml")
    assert (_window.title, _window.layout) == ("Records", "qt_QVBoxLayout"), "window: fields"
    assert _window.style == {"QLabel": {"color": "red"}}, "window: style as written"

    # step : 안쪽 부품 - 부품마다 자신의 선언
    _table = _window.items["list"].items["table"]
    assert isinstance(_table, Widget_Config) and _table.object_type == "Table_View", "widget: nested"
    assert (_table.title, _table.items, _table.action, _table.args) == (None, {}, {}, {}), "widget: unwritten"

    # step : 나눈 파일 - 그것을 적은 파일의 폴더 기준
    _detail = _window.items["detail"].items
    assert list(_detail) == ["note", "doc"] and _detail["doc"].args == {"depth": 2}, f"file: {_detail}"
    with pytest.raises(FileNotFoundError):
        _Declared("missing_file.yaml")

    # step : 창에 딸린 popup
    _pick = _window.link["pick"]
    assert _pick == Link_Config(object_type="Pick_Popup", title="Pick", args={"modal": True}), f"link: {_pick}"

    # step : 메뉴 - 하위 메뉴와 그 안의 항목
    _file = _window.action["menu"]["file"]
    assert isinstance(_file, Action_Config) and _file.args == {}, "action: submenu"
    assert _file.items["open"].args == {"shortcut": "Ctrl+O"}, "action: inside"

    # step : 실패 - 오류 메시지에 위치를 표시
    for _case, (_error, _text) in _BAD.items():
        with pytest.raises(_error, match=_text):
            _Declared("config_bad.yaml", _case)
            pytest.fail(f"{_case}: expected {_error.__name__}")
