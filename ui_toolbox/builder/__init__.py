"""설정 dict 로 창을 채우는 `Fill` - 창에 자리를 준비(`_window`), 그 자리에 부품을 채움(`_widget`)

- 파일을 모름 - 여러 파일로 나눠 쓰기는 python_toolbox `Meta` 의 `${file@...}`
- 딸린 popup 에는 style 을 적용하지 않음 - 그 page 가 적용한 것을 덮게 됨
"""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QWidget

from ..style import TOKENS, Space
from ._make import At
from ._menu import Add_actions
from ._sheet import Sheets
from ._widget import Add_items
from ._window import ROOT, Add_links, Check_window, Open, Window_Config
from .names import Attach


def Fill(
    window: QWidget, config: dict[str, Any], style: dict | None = None, space: dict[str, int] | None = None
) -> None:
    """이미 만들어진 창을 채움 - 만든 것은 `window` 의 `items`, `link`, `action` 묶음에

    Args:
        window: `Main`, `Popup` 을 상속한 page
        config: 설정 - 보통 `Meta` 의 `Get()`, field 는 `_window` 의 `Window_Config`
        style: 공통 style - `style.Base` 의 반환값, 없으면 적용하지 않음
        space: 배치의 여백과 간격 - `style.Space` 의 반환값, 없으면 기본 토큰

    Raises:
        TypeError: 선언에 없는 field, 다른 자료형, 창이 아닌 `window`,
            생성자가 받지 않는 인자
        ValueError: 선언의 규칙에 어긋남, 자식을 받지 않는 부품의 자식, 잘못된 `place`
        KeyError: 없는 이름, 중복된 key
    """
    with At(ROOT):
        _config = Window_Config(**config)
    Check_window(_config)
    _space = Space(TOKENS) if space is None else space
    _sheets = Sheets()

    _holder, _adapter = Open(window, _config, _space)
    _style = _sheets.Add(window, dict(style or {}), _config.style, ROOT, always=True)
    Attach(window, ("items", "link", "action"), ROOT)
    Add_links(window, _config.link, _sheets)
    Add_actions(window, _holder, _adapter, _config.action, ROOT)
    Add_items(window, _holder, _adapter, _config.items, _style, _space, _sheets, ROOT)
    _sheets.Apply()
