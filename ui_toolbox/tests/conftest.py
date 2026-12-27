"""모든 테스트가 함께 쓰는 Qt 앱 - 화면 없이 실행

`QT_QPA_PLATFORM` 의 기본값을 여기서 설정 - 실행할 때 환경 변수가 필요 없음
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # `QApplication` 보다 먼저

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session", autouse=True)
def _qt_app() -> QApplication:
    """프로세스에 하나 - 위젯보다 먼저 생성해야 함"""
    return QApplication.instance() or QApplication([])
