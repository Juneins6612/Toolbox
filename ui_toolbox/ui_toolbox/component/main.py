"""root 창 `Main`"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ClassVar

from PySide6.QtWidgets import QMainWindow, QWidget

from ._adapter import Adapter, Window_Adapter


class _Main_Adapter(Window_Adapter):
    """본문은 central widget - 창 자신의 배치는 Qt 의 것"""

    @classmethod
    def Body(cls, window: QMainWindow) -> QWidget:
        _body = QWidget()
        window.setCentralWidget(_body)
        return _body

    @classmethod
    def Padding(cls, window: QMainWindow, body: QWidget) -> list[tuple[QWidget, str]]:
        return [(body, "page_padding")]


class Main(QMainWindow):
    """root 창 하나 - 닫힐 때 호출할 함수를 보관

    내용, 상태, 신호 연결은 하위 클래스가 정의
    """

    ADAPTER: ClassVar[type[Adapter]] = _Main_Adapter

    def __init__(self, size: list[int] | None = None, parent: QWidget | None = None) -> None:
        """
        Args:
            size: 처음 크기 `(폭, 높이)` - 없으면 Qt 기본

        Raises:
            ValueError: 원소가 둘이 아닌 `size`
        """
        if size is not None and len(size) != 2:
            raise ValueError(f"size must be (width, height) - got {size!r}")
        super().__init__(parent)
        if size is not None:
            self.resize(*size)
        self._stops: list[Callable[[], Any]] = []

    def On_close(self, stop: Callable[[], Any]) -> None:
        """창이 닫힐 때 호출할 함수 추가 - 추가한 순서로 호출

        감시, 타이머, 프로세스의 정지에 사용
        """
        self._stops.append(stop)

    def closeEvent(self, event) -> None:
        for _stop in self._stops:
            _stop()
        super().closeEvent(event)
