"""앱 실행의 흐름 - `App_Config` 를 상속한 설정을 읽고 `Open_app` 으로 page 를 표시

입력 파일 없음 - 설정 파일은 `tmp_path` 에 작성, page 는 빈 `Main`
"""

from __future__ import annotations

from dataclasses import field

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.meta.meta import Meta

from ui_toolbox.app import App_Config, Open_app
from ui_toolbox.component.main import Main


class _My_Config(App_Config):
    project: dict[str, str] = field(default_factory=dict)


def test_app_flow(tmp_path):
    # step : 소비처의 설정 - 자신의 field 를 추가, 일부만 적은 파일
    _file = tmp_path / "app.yaml"
    _file.write_text("size: [640, 480]\ntokens: {accent: '#123456'}\nproject: {a: /x}\n", encoding="utf-8")
    _meta = Meta(_My_Config().To_dict())
    _meta.Load(_file)
    _config = _My_Config(**_meta.Get())
    assert (_config.size, _config.project) == ((640, 480), {"a": "/x"}), "config: read"
    Write_to(_file, _config.To_dict()).Unwrap()
    assert _My_Config(**Read_from(_file).Unwrap()) == _config, "config: written and back"

    # step : 실행 - 토큰은 `build` 로, 크기는 page 에, 종료 코드를 반환
    _seen: list = []
    _pages: list = []

    def _build(tokens):
        _seen.append(tokens["accent"])
        QTimer.singleShot(0, QApplication.quit)          # 이벤트 루프가 시작되면 바로 종료
        _pages.append(Main())
        return _pages[-1]

    assert Open_app(_build, _config) == 0, "open: exit code"
    assert _seen == ["#123456"], "open: tokens passed to build"
    assert (_pages[0].width(), _pages[0].height()) == (640, 480), "open: size"
    assert Open_app(_build) == 0 and _pages[1].width() == App_Config().size[0], "open: defaults"
    with pytest.raises(KeyError):
        Open_app(_build, App_Config(tokens={"no_such": 1}))
