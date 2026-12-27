"""테스트용 프로세스 함수 - spawn 방식의 자식 프로세스도 import"""
from __future__ import annotations

import multiprocessing
import time
from pathlib import Path

from python_toolbox.runtime.flow import (
    LOCK_FILE,
    START_METHOD,
    Follow_parent,
    Run,
)
from python_toolbox.system import File_Lock
from tests.support._jobs import Waiting

#: 부모가 종료되지 않을 때 스스로 끝나는 시간(초)
LIMIT = 10.0


def _Child(folder: str) -> None:
    """`Follow_parent` 를 호출하고 대기하는 자식 - 끝날 때까지 `child/` 를 잠금"""
    Follow_parent()
    _folder = Path(folder) / "child"
    with File_Lock(_folder / LOCK_FILE):
        (_folder / "started").touch()
        time.sleep(LIMIT)


def Host_child(folder: str) -> None:
    """자식 하나를 직접 시작하는 host"""
    _child = multiprocessing.get_context(START_METHOD).Process(
        target=_Child, args=(folder,)
    )
    _child.start()
    _child.join()


def Host_workers(folder: str) -> None:
    """`Run` 의 worker 둘을 가진 host - worker 는 결과 폴더를 잠금"""
    Run(Waiting(), folder, {"a": {}, "b": {}}, workers=2)


def Hold_lock(folder: str) -> None:
    """`held` 파일로 점유를 알리고 `release` 파일이 생길 때까지 잠금 유지"""
    with File_Lock(Path(folder) / "lock"):
        (Path(folder) / "held").write_text("1")
        _until = time.monotonic() + LIMIT
        while not (Path(folder) / "release").exists() and time.monotonic() < _until:
            time.sleep(0.05)
