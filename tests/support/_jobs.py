"""테스트용 job - spawn 방식의 자식 프로세스도 import

`key` 는 `workspace` 안의 자기 폴더 - 없으면 `workspace` 에 바로 씀
"""
from __future__ import annotations

import ctypes
import os
import signal
import sys
import threading
import time
from enum import auto
from pathlib import Path
from typing import Any

from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.flow import (
    Base_Job,
    Check_stop,
    Job_Failure,
    Job_Stop,
    Run,
)
from python_toolbox.runtime.node.base import Base_Node
from python_toolbox.runtime_status import Failure, Stop
from python_toolbox.system import File_Lock

#: 중단 요청이 없을 때 스스로 끝나는 시간(초)
LIMIT = 10.0
#: job 이 자기 폴더에 거는 잠금 파일
LOCK_FILE = ".lock"


def _Folder(workspace: Path, key: str) -> Path:
    """`workspace` 안의 자기 폴더를 만듦"""
    _folder = workspace / key
    _folder.mkdir(parents=True, exist_ok=True)
    return _folder


class Custom_Failure(Failure):
    """소비처가 정한 실패 - 번호는 `Run_Failure` 와 겹침"""

    CUSTOM = auto()


class Custom_Stop(Stop):
    """소비처가 정한 중단"""

    ENOUGH = auto()


class Double_State(Base_Node):
    value: int
    result: int


class Whole_State(Base_Node):
    source: int
    pid: int
    setup: int
    second: Double_State


class Double(Base_Job):
    """입력의 `rate` 배 - `Setup` 의 멤버는 pickle 불가"""

    def __init__(self, rate: int = 2) -> None:
        self.rate = rate

    def Setup(self) -> None:
        self.lock = threading.Lock()
        self.setup_count = getattr(self, "setup_count", 0) + 1

    def Work(self, workspace: Path, value: int) -> Double_State:
        with self.lock:
            _state = Double_State(value=value, result=value * self.rate)
        Write_to(workspace / "state.yaml", _state.To_dict()).Unwrap()
        return _state


class Whole(Base_Job):
    """`first` 의 결과가 `second` 의 입력인 상위 job"""

    def __init__(self, first: Double, second: Double) -> None:
        self.first, self.second = first, second

    def Work(self, workspace: Path, source: int, key: str = "") -> Whole_State:
        _folder = _Folder(workspace, key)
        _first = self.first.Work(_folder / "first", source)
        _second = self.second.Work(_folder / "second", _first.result)
        _state = Whole_State(
            source=source, pid=os.getpid(), setup=self.first.setup_count,
            second=_second
        )
        Write_to(_folder / "state.yaml", _state.To_dict()).Unwrap()
        return _state


class Model(Base_Job):
    """여러 하위 job 이 함께 쓰는 자원 - `Setup` 의 멤버는 pickle 불가"""

    def Setup(self) -> None:
        self.lock = threading.Lock()
        self.setup_count = getattr(self, "setup_count", 0) + 1


class Using(Base_Job):
    """받은 자원을 쓰는 하위 job"""

    def __init__(self, model: Model) -> None:
        self.model = model


class Sharing(Base_Job):
    """자원 하나를 두 하위 job 에 나눠 준 상위 job - 다른 자원이면 실패"""

    def __init__(self, first: Using, second: Using) -> None:
        self.first, self.second = first, second

    def Work(self, workspace: Path, key: str) -> None:
        if self.first.model is not self.second.model:
            raise ValueError("not the same model")
        with self.first.model.lock:
            (_Folder(workspace, key) / "count").write_text(
                str(self.first.model.setup_count)
            )


class Ending(Base_Job):
    """입력이 지정한 방식으로 종료"""

    def Work(self, workspace: Path, how: str) -> None:
        workspace.mkdir(parents=True, exist_ok=True)
        if how == "custom":
            raise Job_Failure(Custom_Failure.CUSTOM, "custom failure")
        if how == "enough":
            raise Job_Stop(Custom_Stop.ENOUGH, "limit reached")
        if how == "boom":
            raise ValueError("boom")
        if how == "held":
            raise File_Lock.Held("device busy")
        if how == "read":
            (workspace / "bad.json").write_text("{")
            Read_from(workspace / "bad.json")
        if how == "die":
            os._exit(3)
        if how == "exit":
            sys.exit("bad license")
        if how == "crash":
            ctypes.string_at(0)
        if how == "kill":
            os.kill(os.getpid(), signal.SIGKILL)
        (workspace / "done").write_text(how)


class Group(Base_Job):
    """하위 job 을 묶어 들고만 있는 job"""

    def __init__(self, first: Base_Job, second: Base_Job) -> None:
        self.first, self.second = first, second


class Late(Base_Job):
    """`flag` 파일이 생기기 전에는 `Setup` 이 중간에 실패"""

    def __init__(self, flag: Path) -> None:
        self.flag = flag

    def Setup(self) -> None:
        self.lock = threading.Lock()
        if not self.flag.is_file():
            raise RuntimeError("no model yet")
        self.model = self.flag.read_text()

    def Work(self, workspace: Path) -> None:
        (_Folder(workspace, "") / "got").write_text(self.model)


class Outer(Base_Job):
    """`Work` 안에서 `Run` 으로 하위를 실행 - 하위의 종료 상태를 `ends` 에"""

    def __init__(self, inner: Base_Job, workers: int = 1) -> None:
        self.inner, self.workers = inner, workers

    def Work(self, workspace: Path, key: str = "", **inputs: Any) -> None:
        _folder = _Folder(workspace, key)
        _ends = Run(self.inner, _folder, inputs, workers=self.workers)
        (_folder / "ends").write_text(
            " ".join(str(int(_r.status)) for _r in _ends.values())
        )
        Check_stop()


class Broken_setup(Double):
    def Setup(self) -> None:
        super().Setup()
        raise RuntimeError("no model")


class Dying_setup(Base_Job):
    """`Setup` 도중 프로세스가 종료"""

    def Setup(self) -> None:
        os._exit(3)


class Waiting(Base_Job):
    """자기 폴더를 잠그고 `started` 파일로 시작을 알린 뒤 중단 요청까지 대기"""

    def Work(self, workspace: Path, key: str, step: float = 0.05) -> None:
        _folder = _Folder(workspace, key)
        with File_Lock(_folder / LOCK_FILE, wait=False):
            (_folder / "started").touch()
            _until = time.monotonic() + LIMIT
            while time.monotonic() < _until:
                Check_stop()
                time.sleep(step)
