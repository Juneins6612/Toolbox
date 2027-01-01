"""job 의 예외와 종료 상태 - 다른 flow 모듈을 모름

- job 의 상태 : 처리 과정이 어떻게 끝났는지 - job 이 결정
- 실행의 상태 : job 을 끝까지 실행할 수 있었는지 - job 의 결과가 없을 때만
"""
from __future__ import annotations

import traceback
from enum import auto
from types import TracebackType

from ...runtime_status import Failure, Result, Runtime_Status
from ...system import File_Lock

__all__ = ["Job_Failure", "Job_Stop", "Run_Failure"]


class Run_Failure(Failure):
    """실행의 실패 - job 의 실패와는 `isinstance` 로 구분"""

    #: 다른 쪽이 점유 중 - job 이 건 `File_Lock` 의 `Held`
    LOCKED = auto()
    #: 일부 입력만 실패 - 전체 상태에만 사용
    PARTIAL = auto()
    #: 맡은 프로세스의 비정상 종료
    DIED = auto()


class Job_Failure(Exception):
    """지정한 상태로 끝나는 실패 - `Setup`, `Work` 에서 발생

    Attributes:
        status: 실패의 상태
    """

    def __init__(self, status: int, message: str) -> None:
        """
        Raises:
            ValueError: 음수가 아닌 상태
        """
        if status >= 0:
            raise ValueError(f"{status!r}: not a failure")
        super().__init__(message)
        self.status = status


class Job_Stop(Exception):
    """지정한 상태로 끝나는 중단 - 멈추는 조건, 중단 요청. 과정을 마친 것은 `return`

    Attributes:
        status: 중단의 상태
    """

    def __init__(self, status: int, message: str) -> None:
        """
        Raises:
            ValueError: 양수가 아닌 상태
        """
        if status <= 0:
            raise ValueError(f"{status!r}: not a stop")
        super().__init__(message)
        self.status = status


class Outcome:
    """`with` 안의 예외를 종료 상태로 변환

    `KeyboardInterrupt` 처럼 `Exception` 이 아닌 예외는 그대로 전파

    Attributes:
        end: 종료 상태
    """

    def __init__(self, done: str = "") -> None:
        """
        Args:
            done: 성공의 문구
        """
        self.end = Result(Runtime_Status.OK, done)

    def __enter__(self) -> Outcome:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None,
        trace: TracebackType | None
    ) -> bool:
        if not isinstance(error, Exception):
            return False
        self.end = Ended(error)
        return True


def Ended(error: Exception) -> Result:
    """예외에 대응하는 job 의 종료 상태

    `Job_Failure`, `Job_Stop` 은 그 상태와 문구, `File_Lock.Held` 는 `LOCKED`,
    나머지는 `FAILED`
    """
    if isinstance(error, Job_Stop):
        return Result(error.status, str(error))
    if isinstance(error, Job_Failure):
        return Result(error.status, str(error), Trace(error))
    if isinstance(error, File_Lock.Held):
        return Result(Run_Failure.LOCKED, str(error), Trace(error))
    return Result(Runtime_Status.FAILED, Named(error), Trace(error))


def Named(error: BaseException) -> str:
    """예외의 문구 - `<예외 이름>: <메시지>`"""
    return f"{type(error).__name__}: {error}"


def Trace(error: BaseException) -> str:
    """예외의 trace - 원인이 된 예외까지"""
    return "".join(
        traceback.format_exception(type(error), error, error.__traceback__)
    )
