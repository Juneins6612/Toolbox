"""진행 테스트용 job - `Run` 의 다른 프로세스도 import 하는 모듈, Qt 를 모름"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

from python_toolbox.runtime.flow import Base_Job, Check_stop, Run

#: 멈춤 요청이 없을 때 스스로 끝나는 시간(초)
LIMIT = 10.0


class Ending(Base_Job):
    """로그 한 줄을 남기고 끝남 - 입력이 `boom` 이면 실패"""

    def Work(self, workspace: Path, how: str) -> None:
        logging.getLogger("job.ending").info("working")
        if how == "boom":
            raise ValueError("boom")


class Waiting(Base_Job):
    """`<workspace>/<key>/started` 파일로 시작을 알리고 멈춤 요청까지 기다림"""

    def Work(self, workspace: Path, key: str) -> None:
        _folder = workspace / key
        _folder.mkdir(parents=True, exist_ok=True)
        (_folder / "started").touch()
        _until = time.monotonic() + LIMIT
        while time.monotonic() < _until:
            Check_stop()
            time.sleep(0.02)


class Outer(Base_Job):
    """`Work` 안에서 다시 `Run`"""

    def __init__(self, inner: Base_Job) -> None:
        self.inner = inner

    def Work(self, workspace: Path, **inputs: Any) -> None:
        Run(self.inner, workspace, inputs)
