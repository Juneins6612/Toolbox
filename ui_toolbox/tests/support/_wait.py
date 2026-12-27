"""진행 테스트의 공용 helper - 다른 스레드의 신호를 기다림"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtTest import QTest


def Wait(ready: Callable[[], bool], ms: int = 8000) -> None:
    """`ready()` 가 True 가 될 때까지 Qt 이벤트를 처리

    Raises:
        AssertionError: `ms` 안에 True 가 되지 않음
    """
    for _ in range(ms // 10):
        if ready():
            return
        QTest.qWait(10)
    raise AssertionError("wait: condition not met in time")
