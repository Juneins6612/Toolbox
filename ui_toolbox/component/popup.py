"""다른 창 위에 뜨는 창 `Popup`"""

from __future__ import annotations

from typing import ClassVar

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from ._adapter import Adapter, Window_Adapter


class _Popup_Adapter(Window_Adapter):
    """본문은 `body` - 창 자신의 배치에는 `body` 와 확인 / 취소 줄"""

    @classmethod
    def Body(cls, window: Popup) -> QWidget:
        return window.body

    @classmethod
    def Padding(cls, window: Popup, body: QWidget) -> list[tuple[QWidget, str]]:
        return [(window, "page_padding"), (body, "box_padding")]


class Popup(QDialog):
    """popup 하나 - `modal` 과 `result` 는 서로 독립

    확인 / 취소는 Qt 의 `accepted`, `rejected` 신호로 - 입력한 값은 여는 쪽이 직접 읽음

    Attributes:
        body: 본문 위젯 - 배치는 채우는 쪽이 넣음, 확인 / 취소 줄은 그 아래
    """

    ADAPTER: ClassVar[type[Adapter]] = _Popup_Adapter

    def __init__(self, modal: bool = False, result: bool = False, size: list[int] | None = None,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            modal: 부모를 막는지
            result: 확인 / 취소 줄이 있는지
            size: 처음 크기 `(폭, 높이)` - 없으면 Qt 기본

        Raises:
            TypeError: bool 이 아닌 `modal`, `result`
            ValueError: 원소가 둘이 아닌 `size`
        """
        for _name, _v in (("modal", modal), ("result", result)):
            if not isinstance(_v, bool):
                raise TypeError(f"{_name} must be bool - got {_v!r}")
        if size is not None and len(size) != 2:
            raise ValueError(f"size must be (width, height) - got {size!r}")
        super().__init__(parent)
        if size is not None:
            self.resize(*size)
        self._blocking = modal
        self.body = QWidget()
        _lay = QVBoxLayout(self)
        _lay.addWidget(self.body, stretch=1)
        if result:
            _row = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
            _row.accepted.connect(self.accept)
            _row.rejected.connect(self.reject)
            _lay.addWidget(_row)

    def Is_blocking(self) -> bool:
        """부모를 막는 popup 인지"""
        return self._blocking

    def open(self) -> None:
        """popup 을 표시 - `modal` 이면 닫힐 때까지 반환하지 않음"""
        if self._blocking:
            self.exec()
            return
        self.show()
