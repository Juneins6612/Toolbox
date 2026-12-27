"""python_toolbox `Run` 을 다른 스레드에서 실행하는 `Runner` - 진행은 신호로, 위젯을 모름"""

from __future__ import annotations

import threading
import traceback
from collections.abc import Mapping
from multiprocessing.synchronize import Event
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal
from python_toolbox.runtime.flow import Base_Job, Run, Stop_signal
from python_toolbox.runtime_status import Result, Runtime_Status


class Runner(QObject):
    """`Run` 하나를 다른 스레드에서 실행 - 신호는 이 객체의 스레드에서 발생

    Attributes:
        started: 시작 - 작업 이름, 요청 수, 프로세스 수
        ended: 입력 하나의 끝 - 입력 이름, `Result`, 끝난 수
        finished: 전체의 끝 - 입력 이름 -> `Result`, `Run` 의 반환값
    """

    started = Signal(str, int, int)
    ended = Signal(str, object, int)
    finished = Signal(object)
    _end = Signal(str, object)
    _finish = Signal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._end.connect(self._on_end)
        self._finish.connect(self._on_finish)
        #: 실행 중인 `Run` 의 중단 신호 - 실행 중이 아니면 None
        self._stop: Event | None = None
        self._count = 0

    @property
    def running(self) -> bool:
        """`Start` 부터 `finished` 직전까지"""
        return self._stop is not None

    def Start(
        self, name: str, job: Base_Job, workspace: str | Path, inputs: Mapping[str, Any], workers: int = 1,
        log: str | Path | None = None, level: str = "INFO"
    ) -> None:
        """실행을 시작하고 바로 반환 - `name` 외의 인자는 `Run` 에 그대로

        `Run` 의 예외는 끝나지 못한 입력의 `FAILED` 로 전달 - `ended`, `finished` 는 그대로 발생

        Args:
            name: 표시할 작업 이름

        Raises:
            RuntimeError: 앞의 실행이 끝나지 않음
            ValueError: 입력 0개
        """
        if self.running:
            raise RuntimeError("runner already running")
        if not inputs:
            raise ValueError("no inputs")
        self._stop, self._count = Stop_signal(), 0
        self.started.emit(name, len(inputs), workers)
        threading.Thread(
            target=self._work, args=(job, workspace, dict(inputs), workers, self._stop, log, level),
            name="runner", daemon=True
        ).start()

    def Stop(self) -> None:
        """중단 요청 - 실행 중이 아니면 동작 없음"""
        if self._stop is not None:
            self._stop.set()

    def _work(
        self, job: Base_Job, workspace: str | Path, inputs: dict[str, Any], workers: int, stop: Event,
        log: str | Path | None, level: str
    ) -> None:
        """다른 스레드에서 `Run` 을 실행 - 신호로만 알림"""
        _ended: dict[str, Result] = {}

        def _Tell(name: str, result: Result) -> None:
            _ended[name] = result
            self._end.emit(name, result)

        try:
            _results = Run(job, workspace, inputs, workers, stop, log, level, _Tell)
        except Exception as _e:
            _lost = Result(Runtime_Status.FAILED, f"{type(_e).__name__}: {_e}", traceback.format_exc())
            for _name in inputs:
                if _name not in _ended:
                    _Tell(_name, _lost)
            _results = {_n: _ended[_n] for _n in inputs}
        self._finish.emit(_results)

    def _on_end(self, name: str, result: Result) -> None:
        self._count += 1
        self.ended.emit(name, result, self._count)

    def _on_finish(self, results: dict[str, Result]) -> None:
        self._stop = None
        self.finished.emit(results)
