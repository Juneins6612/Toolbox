"""종료 상태와 결과 - 다른 모듈을 모름

종류의 확장 - `Failure`, `Stop` 을 상속한 enum 에 `auto()` 로 선언

    class Train_Failure(Failure):
        NO_DATA = auto()

- 이름은 `*_Failure`, `*_Stop` - 앞은 선언한 모듈의 구분
- 따로 선언한 enum 끼리는 번호가 겹침 - `==` 대신 부호, `is`, `isinstance` 로 구분
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any


class Runtime_Status(IntEnum):
    """종료 상태의 기준 - 0 은 성공, 양수는 중단, 음수는 실패"""

    #: 종류를 구분하지 않는 실패
    FAILED = -1
    #: 성공
    OK = 0
    #: 종류를 구분하지 않는 중단
    STOPPED = 1


class Failure(IntEnum):
    """실패의 종류를 선언하는 부모 - `auto()` 가 `FAILED` 다음부터 아래로

    멤버 추가 금지 - 멤버가 있는 enum 은 상속 불가
    """

    def _generate_next_value_(  # type: ignore[override]
        name: str, start: int, count: int, last_values: list[Any]
    ) -> int:
        return min(last_values, default=min(Runtime_Status)) - 1


class Stop(IntEnum):
    """중단의 종류를 선언하는 부모 - `auto()` 가 `STOPPED` 다음부터 위로

    멤버 추가 금지 - 멤버가 있는 enum 은 상속 불가
    """

    def _generate_next_value_(  # type: ignore[override]
        name: str, start: int, count: int, last_values: list[Any]
    ) -> int:
        return max(last_values, default=max(Runtime_Status)) + 1


@dataclass(frozen=True)
class Result:
    """종료 상태와 문구 - tuple 처럼 나눠 받을 수 없음

    Attributes:
        status: `Runtime_Status`, 또는 `Failure`, `Stop` 을 상속한 enum 의 멤버
        reason: 실패, 중단의 이유 - 성공이면 빈 문자열 또는 안내
        trace: 실패한 예외의 trace - 성공, 중단, 남은 것이 없으면 None. `==` 에는 무시
    """

    status: int
    reason: str = ""
    trace: str | None = field(default=None, compare=False, repr=False)
