"""대기 중인 입력을 하나씩 꺼내 처리하는 프로세스 - 입력이 모두 몇 개인지 모름

- `Loop` : 프로세스 하나의 반복문 - 입력을 꺼내고 끝을 알리는 함수만 받음
- `Consume` : 프로세스마다 `Loop` 하나 - 프로세스가 하나면 현재 프로세스에서 바로
"""
from __future__ import annotations

import faulthandler
import multiprocessing
import os
import signal
import tempfile
import threading
from collections.abc import Callable
from contextlib import nullcontext
from contextvars import ContextVar
from multiprocessing.connection import Connection, wait
from multiprocessing.process import BaseProcess
from multiprocessing.synchronize import Event
from pathlib import Path
from typing import Any

from ...log import Write_log
from ...runtime_status import Result, Runtime_Status
from ...system import File_Lock
from .error import Job_Stop, Named, Outcome, Run_Failure, Trace
from .job import Base_Job

__all__ = [
    "LOCK_FILE", "LOGGER", "START_METHOD",
    "Check_stop", "Follow_parent", "Stop_signal"
]

#: 자식 프로세스의 시작 방식 - 부모의 handler, 열린 자원을 상속하지 않음
START_METHOD = "spawn"
#: 결과 폴더의 잠금 파일
LOCK_FILE = ".lock"
#: 종료 로그의 logger - job 의 로그는 하위 이름(`job.first`)으로
LOGGER = "job"

#: 현재 실행의 중단 신호 - 스레드마다 별도
STOP: ContextVar[Event | None] = ContextVar("STOP", default=None)

#: 입력 하나 - (이름, 결과 폴더, 값)
Item = tuple[str, Path, Any]
#: 다음 입력을 꺼냄 - 없으면 None
Take = Callable[[], "Item | None"]
#: 입력 하나의 끝을 알림 - (이름, 종료 상태)
Tell = Callable[[str, Result], None]


def Stop_signal() -> Event:
    """`Run` 의 중단 신호 - `set()` 으로 요청, 스레드와 프로세스가 공유"""
    return multiprocessing.get_context(START_METHOD).Event()


def Check_stop() -> None:
    """중단 요청 확인 - 오래 걸리는 `Work` 안에서 주기적으로 호출

    `Run` 밖에서는 동작 없음

    Raises:
        Job_Stop: 중단 요청
    """
    _stop = STOP.get()
    if _stop is not None and _stop.is_set():
        raise Job_Stop(Runtime_Status.STOPPED, "stop requested")


def Follow_parent() -> None:
    """부모 프로세스가 종료되면 현재 프로세스도 종료 - 자식의 시작 때 한 번 호출

    - 부모의 SIGKILL, OOM 종료도 감지
    - 정리 작업과 유예 없이 즉시 종료

    Raises:
        RuntimeError: `multiprocessing` 의 자식 프로세스가 아님
    """
    _parent = multiprocessing.parent_process()
    if _parent is None:
        raise RuntimeError("not a multiprocessing child - no parent to follow")
    _watch = threading.Thread(
        target=_Follow, args=(_parent.sentinel,), name="follow-parent", daemon=True
    )
    _watch.start()


def _Follow(sentinel: int) -> None:
    wait([sentinel])
    os._exit(1)


def Consume(
    job: Base_Job, take: Take, tell: Tell, workers: int,
    log: Path | None, level: str
) -> None:
    """입력이 없을 때까지 처리 - 끝난 프로세스부터 다음 입력을 꺼냄

    Args:
        workers: 프로세스 수 - 1 이면 현재 프로세스에서 `job` 을 그대로 사용
        log: 다른 프로세스의 기록도 남길 로그 파일
        level: 로그 파일의 수준
    """
    if workers == 1:
        Loop(job, take, tell)
    else:
        _Serve(job, take, tell, workers, log, level)


def Loop(job: Base_Job, take: Take, tell: Tell) -> None:
    """프로세스 하나의 반복문 - 준비 한 번, 입력마다 `Work` 한 번"""
    with Outcome() as _ready:
        Make_ready(job)
    while (_item := take()) is not None:
        _name, _folder, _value = _item
        tell(_name, (
            _One(job, _name, _folder, _value)
            if _ready.end.status == Runtime_Status.OK else _ready.end
        ))


def Make_ready(job: Base_Job) -> None:
    """하위 job 부터 차례로 `Setup` - 이미 끝난 job 은 제외, 실패하면 다음에 다시"""
    if job._ready:
        return
    if job._given is None:
        job._given = frozenset(job.__dict__)
    for _member in list(job.__dict__.values()):
        if isinstance(_member, Base_Job):
            Make_ready(_member)
    job.Setup()
    job._ready = True


def _One(job: Base_Job, name: str, folder: Path, value: Any) -> Result:
    """폴더를 잠그고 `Work` 한 번 실행 - `Work` 안의 예외는 모두 job 의 결과"""
    with Outcome() as _before:
        Check_stop()
        try:
            with File_Lock(folder / LOCK_FILE, wait=False):
                with Outcome(f"{name} done") as _work:
                    if isinstance(value, dict):
                        job.Work(folder, **value)
                    else:
                        job.Work(folder, value)
                return _work.end
        except File_Lock.Held as _e:
            return Result(Run_Failure.LOCKED, str(_e), Trace(_e))
    return _before.end


def _Serve(
    job: Base_Job, take: Take, tell: Tell, workers: int,
    log: Path | None, level: str
) -> None:
    """다른 프로세스의 `Loop` 들에 입력을 전달 - 달라고 할 때마다 하나씩

    비정상 종료된 프로세스는 맡은 입력만 실패 - 남은 입력이 있으면 새 프로세스를 시작
    """
    _context = multiprocessing.get_context(START_METHOD)
    #: 예외 없는 비정상 종료의 trace 를 프로세스마다 남기는 폴더
    _crash = tempfile.TemporaryDirectory()
    #: 연결 -> (프로세스, 맡은 입력)
    _busy: dict[Connection, tuple[BaseProcess, Item | None]] = {}

    def _Start() -> None:
        # 준비 중의 종료도 입력 하나의 실패 - 먼저 맡겨서 무한 반복 방지
        _item = take()
        if _item is None:
            return
        _mine, _its = _context.Pipe()
        _process = _context.Process(
            target=_Child,
            args=(_its, job, STOP.get(), log, level, Path(_crash.name))
        )
        _process.start()
        _its.close()
        _busy[_mine] = _process, _item

    def _Give(mine: Connection) -> None:
        _process, _item = _busy[mine]
        _item = _item or take()
        if _item is not None:
            _busy[mine] = _process, _item
            try:
                mine.send(_item)
            except OSError:  # 이미 종료 - 다음 `recv` 에서 처리
                pass
            return
        del _busy[mine]
        mine.close()
        _process.join()

    try:
        for _ in range(workers):
            _Start()
        while _busy:
            for _mine in wait(list(_busy)):
                assert isinstance(_mine, Connection)
                _process, _item = _busy[_mine]
                try:
                    _end = _mine.recv()
                except (EOFError, OSError):
                    _process.join()
                    if _item is not None:
                        tell(_item[0], _Died(_process, Path(_crash.name)))
                    del _busy[_mine]
                    _mine.close()
                    _Start()
                    continue
                if _end is None:
                    _Give(_mine)
                elif _item is not None:
                    tell(_item[0], _end)
                    _busy[_mine] = _process, None
    finally:
        for _mine, (_process, _) in _busy.items():
            _process.terminate()
            _process.join()
            _mine.close()
        _crash.cleanup()


def _Died(process: BaseProcess, crash: Path) -> Result:
    """끝을 알리지 못하고 종료된 프로세스의 상태 - signal 이름, 남긴 trace 까지"""
    _exit = process.exitcode or 0
    _why = next(
        (_s.name for _s in signal.Signals if _s == -_exit), f"exit code {_exit}"
    )
    _file = crash / str(process.pid)
    _trace = _file.read_text(errors="replace") if _file.is_file() else ""
    return Result(Run_Failure.DIED, f"process died ({_why})", _trace or None)


def _Child(
    its: Connection, job: Base_Job, stop: Event | None,
    log: Path | None, level: str, crash: Path
) -> None:
    """다른 프로세스의 `Loop` - 입력은 부모에게 요청해 받고, 끝은 부모에게 보냄"""
    Follow_parent()
    STOP.set(stop)

    def _Take() -> Item | None:
        its.send(None)
        try:
            return its.recv()
        except EOFError:
            return None

    with (
        (crash / str(os.getpid())).open("w") as _file,
        nullcontext() if log is None else Write_log(log, level)
    ):
        faulthandler.enable(_file)
        try:
            Loop(job, _Take, lambda _, _end: its.send(_end))
        except BaseException as _e:  # `sys.exit` 등 - 종료 전에 이유를 알림
            its.send(Result(
                Run_Failure.DIED, f"process died ({Named(_e)})", Trace(_e)
            ))
            raise
        finally:
            faulthandler.disable()
