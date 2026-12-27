"""진행 막대 `Progress_Bar` - 받은 수와 문자열을 표시만, 실행하는 작업은 모름"""

from __future__ import annotations

from PySide6.QtWidgets import QProgressBar, QWidget


class Progress_Bar(QProgressBar):
    """진행 막대 하나 - 전체 수를 모르면 불확정 상태로 표시"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.Report(0, 1)

    def Report(self, done: int, total: int, text: str = "") -> None:
        """진행 상태를 표시

        Args:
            done: 처리한 수
            total: 전체 수 - `0` 이하면 모르는 것으로 보고 처리한 수만 표시
            text: 함께 표시할 문자열
        """
        if total > 0:
            self.setRange(0, total)
            self.setValue(done)
            self.setFormat(f"{text} : %v / %m" if text else "%v / %m")
            return
        self.setRange(0, 0)                      # Qt 의 불확정 상태
        _count = f"({done})" if done else ""
        self.setFormat(" ".join(_p for _p in (text, _count) if _p))
