"""앱의 설정 `App_Config` 와 실행 `Open_app` - 표시할 page 는 소비처가 생성"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import field
from typing import Any

from PySide6.QtWidgets import QApplication, QWidget
from python_toolbox.runtime.node.config import Config

from .style import Palette, Tokens


class App_Config(Config):
    """앱 하나의 설정 - 소비처가 상속해 field 를 추가

    Attributes:
        size: 창의 크기 `(폭, 높이)`
        tokens: 변경할 style 토큰 - 이름은 `style.TOKENS` 의 key
    """

    size: tuple[int, int] = (1280, 860)
    tokens: dict[str, Any] = field(default_factory=dict)


def Open_app(build: Callable[[dict[str, Any]], QWidget], config: App_Config | None = None) -> int:
    """앱을 실행하고 page 를 표시 - 앱이 종료될 때까지 반환하지 않음

    Args:
        build: 토큰 맵을 받아 page 를 반환하는 함수 - `lambda t: My_page(config, t)`,
            palette 를 적용한 뒤 호출
        config: 앱의 설정 - 없으면 기본값

    Returns:
        프로세스의 종료 코드

    Raises:
        KeyError: 모르는 토큰 이름
    """
    _config = App_Config() if config is None else config
    _tokens = Tokens(**_config.tokens)
    _app = QApplication.instance() or QApplication(sys.argv)
    _app.setStyle("Fusion")              # 플랫폼 테마는 palette 를 무시할 수 있음
    _app.setPalette(Palette(_tokens))
    _page = build(_tokens)
    _page.resize(*_config.size)
    _page.show()
    return _app.exec()
