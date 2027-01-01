"""작업의 진행을 표시하는 popup page `Progress_Popup` - 배치는 같은 폴더의 `progress.yaml`"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QWidget
from python_toolbox.runtime.flow import Sum_up
from python_toolbox.runtime.meta.meta import Meta
from python_toolbox.runtime_status import Result

from ...builder import Fill
from ...component import PAGES
from ...component.popup import Popup
from ._runner import Runner

#: 배치 파일
_LAYOUT = Path(__file__).with_name("progress.yaml")


class Progress_Popup(Popup):
    """실행 하나의 진행 - 진행 막대, 전체 상태, 입력마다의 결과 한 줄

    - 소비처가 `runner.Start` 로 실행하면 스스로 표시됨
    - 작업 안의 로그와 traceback 은 표시하지 않음 - `runner.Start` 의 `log` 파일에서 확인
    - 창을 닫아도 작업은 계속 - 멈추려면 `runner.Stop`

    Attributes:
        runner: `Run` 을 실행하는 멤버 - 결과는 소비처도 그 신호로 받음
    """

    def __init__(
        self, modal: bool = False, size: list[int] | None = None, parent: QWidget | None = None
    ) -> None:
        """
        Args:
            modal: 부모를 막는지
            size: 처음 크기 `(폭, 높이)` - 없으면 Qt 기본
        """
        super().__init__(modal=modal, result=False, size=size, parent=parent)
        _meta = Meta()
        _meta.Load(_LAYOUT)
        Fill(self, _meta.Get())
        self.runner = Runner(self)
        self._name = ""
        self.runner.started.connect(self._on_started)
        self.runner.ended.connect(self._on_ended)
        self.runner.finished.connect(self._on_finished)
        _row = self.items.buttons.items
        _row.stop.clicked.connect(self._on_stop)
        _row.close.clicked.connect(self.close)

    def _on_started(self, name: str, total: int, workers: int) -> None:
        self._name = name
        _view, _row = self.items.view.items, self.items.buttons.items
        _view.bar.Report(0, total)
        _view.state.setText(f"{name} - 실행 중, 프로세스 {workers}")
        _view.log.clear()
        _row.stop.setEnabled(True)
        _row.close.setEnabled(False)
        self.show()

    def _on_ended(self, name: str, result: Result, count: int) -> None:
        _view = self.items.view.items
        _view.bar.Report(count, _view.bar.maximum())
        _view.log.appendPlainText(_Text(name, result))

    def _on_finished(self, results: dict[str, Result]) -> None:
        _row = self.items.buttons.items
        self.items.view.items.state.setText(_Text(self._name, Sum_up(results)))
        _row.stop.setEnabled(False)
        _row.close.setEnabled(True)

    def _on_stop(self) -> None:
        self.items.buttons.items.stop.setEnabled(False)
        self.runner.Stop()


def _Text(name: str, result: Result) -> str:
    """한 줄 - `<이름> <상태> - <문구>`"""
    return f"{name} {getattr(result.status, 'name', result.status)} - {result.reason}"


PAGES["Progress_Popup"] = Progress_Popup
