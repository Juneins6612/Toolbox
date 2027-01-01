"""부모 종료의 흐름 - host 의 강제 종료 뒤 직접 자식과 `Run` 의 worker 도 종료

자원 파일 없음 - host 와 자식은 `tests/support/_process.py`
"""
from __future__ import annotations

import multiprocessing
import time
from pathlib import Path

import pytest

from python_toolbox.runtime.flow import START_METHOD, Follow_parent
from python_toolbox.system import File_Lock
from tests.support._jobs import LOCK_FILE
from tests.support._process import Host_child, Host_workers

#: 자식의 종료를 기다리는 시간(초) - 자식의 `LIMIT` 이상 금지, 스스로 끝난 것과 구분 불가
WAIT = 5.0


def _Wait_file(path: Path, seconds: float = 30.0) -> None:
    """`path` 가 생길 때까지 대기"""
    _until = time.monotonic() + seconds
    while not path.is_file():
        if time.monotonic() > _until:
            raise AssertionError(f"wait: {path.name} not written in time")
        time.sleep(0.05)


def _Alive(folder: Path) -> bool:
    """자식이 `folder` 의 잠금을 점유 중인지 - 종료되면 OS 가 해제"""
    try:
        with File_Lock(folder / LOCK_FILE, wait=False):
            return False
    except File_Lock.Held:
        return True


def _Gone_after_kill(host, folder: Path, children: list[str]) -> None:
    """host 를 강제 종료한 뒤 자식이 `WAIT` 안에 끝나는지 검사

    Args:
        host: host 프로세스의 함수
        folder: host 의 폴더
        children: 자식마다 잠금을 점유하는 하위 폴더
    """
    _proc = multiprocessing.get_context(START_METHOD).Process(
        target=host, args=(str(folder),)
    )
    _proc.start()
    _folders = [folder / _c for _c in children]
    for _f in _folders:
        _Wait_file(_f / "started")
        assert _Alive(_f), f"{host.__name__}: {_f.name} does not hold its lock"
    _proc.kill()
    _proc.join()
    _until = time.monotonic() + WAIT
    while any(_Alive(_f) for _f in _folders):
        if time.monotonic() > _until:
            raise AssertionError(f"{host.__name__}: children outlived the host")
        time.sleep(0.05)


def test_process_flow(tmp_path):
    # step : not a multiprocessing child - nothing to follow
    with pytest.raises(RuntimeError):
        Follow_parent()

    # step : a direct child ends when its parent is killed
    _Gone_after_kill(Host_child, tmp_path / "direct", ["child"])

    # step : workers end when the process running the job is killed
    _Gone_after_kill(Host_workers, tmp_path / "workers", ["a", "b"])
