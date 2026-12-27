"""입력마다 job 을 실행하는 `Run` - 잠금, 로그, 중단, 실패 처리. job 의 내용은 모름

`job`, `error`, `worker` 의 공개 이름도 여기서 import

소비처의 기본 구조 - 구현은 `Config` 와 `Base_Job` 의 하위 클래스, 나머지는 그대로 사용

    if __name__ == "__main__":
        # 설정 - 기본값, 파일, CLI 인자의 차례로 override
        meta = Meta(Whole_Config().To_dict())
        meta.Load("config.yaml")
        meta.Override(sys.argv[1:])
        config = Whole_Config(**meta.Get())
        # job - 하위부터 만들어 상위에 넘김
        job = Whole(
            Double(**config.first.Get_arg()), Double(**config.second.Get_arg())
        )
        Run(job, "result", {"a": 1, "b": 2})

백그라운드 실행 - 마지막 줄 대신. 실패는 `result()` 를 부를 때 발생

        stop = Stop_signal()
        future = ThreadPoolExecutor(1).submit(
            Run, job, "result", {"a": 1, "b": 2}, stop=stop
        )
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from contextlib import nullcontext
from multiprocessing.reduction import ForkingPickler
from multiprocessing.synchronize import Event
from pathlib import Path
from typing import Any

from ...log import Write_log
from ...runtime_status import Result, Runtime_Status
from .error import Job_Failure, Job_Stop, Run_Failure
from .job import Base_Job
from .worker import (
    LOCK_FILE,
    LOGGER,
    START_METHOD,
    STOP,
    Check_stop,
    Consume,
    Follow_parent,
    Item,
    Stop_signal,
)

__all__ = [
    "LOCK_FILE", "LOGGER", "START_METHOD",
    "Base_Job", "Check_stop", "Follow_parent", "Job_Failure", "Job_Stop",
    "Run", "Run_Failure", "Stop_signal", "Sum_up"
]


def Run(
    job: Base_Job, workspace: str | Path, inputs: Mapping[str, Any],
    workers: int = 1, stop: Event | None = None,
    log: str | Path | None = None, level: str = "INFO",
    on_end: Callable[[str, Result], Any] | None = None
) -> dict[str, Result]:
    """입력마다 `job.Work(workspace / 이름, 입력)` 실행 - 끝날 때까지 반환 없음

    - 입력은 서로 독립 - 하나의 실패, 중단은 다른 입력에 영향 없음
    - job 의 종료 상태는 그대로 전달, 없을 때만 `Run_Failure` - 결과의 저장은 `Work`
    - job 준비(`Setup`)의 실패는 모든 입력의 실패
    - 프로세스가 비정상 종료되면 맡은 입력만 `DIED` - 새 프로세스가 다음 입력부터 처리
        `workers` 가 1 이면 현재 프로세스라 해당 없음
    - 입력은 대기열에 - 먼저 끝난 프로세스가 하나씩 꺼내 처리
    - `Work` 안에서도 호출 가능 - 중단은 반환값에만 남으므로 다음 줄에 `Check_stop`
    - job 과 입력은 프로세스로 복사됨 - 큰 데이터는 경로만 넘기고 `Work` 에서 읽음

    Args:
        job: 실행할 job
        workspace: 결과 폴더 - 입력마다 이름과 같은 하위 폴더
        inputs: 이름 -> 입력 - dict 는 이름 있는 인자들, 나머지는 인자 하나
        workers: 프로세스 수 - 1 이면 현재 프로세스에서 차례로
            2 이상이면 호출 스크립트에 `if __name__ == "__main__"` 필요
        stop: 중단 신호(`Stop_signal`) - 없으면 바깥 `Run` 의 신호, 그것도 없으면
            중단 불가. `Work` 안에서 만든 스레드는 바깥의 신호를 모름
        log: 로그 파일 - 다른 프로세스의 기록도 포함, 없으면 파일에 남기지 않음
            사람이 읽는 기록 - 진행 상황은 로그 대신 `on_end` 로
        level: 로그 파일의 수준
        on_end: 입력 하나가 끝날 때마다 `on_end(이름, 결과)` - `Run` 을 부른 스레드에서
            발생한 예외는 로그에만 남김. `Work` 안의 `Run` 에는 이어지지 않음

    Returns:
        이름 -> 결과 - 순서는 `inputs` 와 같음, 중단되면 남은 입력도 `STOPPED`

    Raises:
        ValueError: 1 미만의 `workers`, 모르는 로그 수준
        ValueError: 입력 0개, `workspace` 밖을 가리키는 이름, 프로세스로 복사할 수 없는 입력
            하나라도 있으면 아무것도 시작하지 않음
        Exception: 프로세스로 복사할 수 없는 job
    """
    if workers < 1:
        raise ValueError("workers must be 1 or more")
    if not inputs:
        raise ValueError("no inputs")
    _root = Path(workspace).resolve()
    for _name in inputs:
        if _root not in (_root / _name).resolve().parents:
            raise ValueError(f"'{_name}': not a folder under the workspace")
    if workers > 1:
        _Check_sendable(inputs)
    _log = None if log is None else Path(log).resolve()
    if stop is None:
        stop = STOP.get()
    _left = iter(inputs.items())
    _results: dict[str, Result] = {}

    def _Take() -> Item | None:
        for _name, _value in _left:
            return _name, _root / _name, _value
        return None

    def _Tell(name: str, result: Result) -> None:
        _results[name] = result
        _Report(name, result)
        if on_end is None:
            return
        try:
            on_end(name, result)
        except Exception:
            logging.getLogger(LOGGER).exception("%s on_end failed", name)

    _token = STOP.set(stop)
    try:
        with nullcontext() if _log is None else Write_log(_log, level):
            Consume(job, _Take, _Tell, workers, _log, level)
        return {_n: _results[_n] for _n in inputs}
    finally:
        STOP.reset(_token)


def Sum_up(results: Mapping[str, Result]) -> Result:
    """`Run` 의 반환값에서 전체 상태를 계산

    - 전부 실패는 `FAILED`, 일부만 실패는 `PARTIAL` - 중단이 섞여도 같음
    - 실패 없이 중단이 있으면 `STOPPED`, 전부 성공은 `OK`

    Returns:
        전체 상태 - 문구는 `<성공한 수> of <전체 수> done`

    Raises:
        ValueError: 빈 결과
    """
    if not results:
        raise ValueError("no results")
    _all = [_r.status for _r in results.values()]
    _failed = sum(_s < 0 for _s in _all)
    _done = sum(_s == 0 for _s in _all)
    _status: int = Runtime_Status.OK
    if _failed == len(_all):
        _status = Runtime_Status.FAILED
    elif _failed:
        _status = Run_Failure.PARTIAL
    elif _done < len(_all):
        _status = Runtime_Status.STOPPED
    return Result(_status, f"{_done} of {len(_all)} done")


def _Check_sendable(inputs: Mapping[str, Any]) -> None:
    """다른 프로세스로 복사할 수 있는 입력인지 검사

    Raises:
        ValueError: 복사할 수 없는 입력
    """
    for _name, _value in inputs.items():
        try:
            ForkingPickler.dumps(_value)
        except Exception as _e:
            raise ValueError(
                f"'{_name}': cannot be sent to another process - {_e}"
            ) from _e


def _Report(name: str, result: Result) -> None:
    """입력 하나의 종료 로그 - 성공, 중단은 INFO, 실패는 trace 를 더한 ERROR"""
    logging.getLogger(LOGGER).log(
        logging.ERROR if result.status < 0 else logging.INFO,
        "%s %s - %s%s", name, getattr(result.status, "name", result.status),
        result.reason, f"\n{result.trace.rstrip()}" if result.trace else ""
    )
