"""job 의 부모 `Base_Job` - 입력의 수, 실행되는 프로세스를 모름"""
from __future__ import annotations

from pathlib import Path
from typing import Any


class Base_Job:
    """입력을 받아 결과를 `workspace` 에 쓰는 작업

    `workspace`
    - 작업에 딸린 모든 것의 기준 폴더 - 결과, 필요하면 함께 쓰는 값
    - 부르는 쪽이 정해 넘김 - job 은 그 위의 폴더를 모름
    - 안의 배치는 job 이 정함 - `workspace / <경로값> / <key>`, 폴더도 job 이 만듦
    - 다른 실행과 같은 자리를 쓸 수 있으면 완성한 경로에 `File_Lock`

    인자
    - `__init__` 은 설정, `Work` 는 입력마다 다른 값
    - 필요한 값만 이름 있는 인자로 선언
    - 하나의 의미를 가진 객체는 인자 하나로 - 인자를 묶기 위한 객체는 만들지 않음
    - 입력마다 다른 값은 멤버에 저장 금지 - 객체 하나를 여러 입력에 재사용

    하위 job
    - 멤버로 선언, 상위의 `Work` 가 하위의 `Work` 를 호출 - 하위는 상위를 모름
    - 하위의 `workspace` 는 상위가 정함 - 따로 두면 `workspace / "first"`,
        같은 기준을 함께 쓰면 `workspace` 그대로
    - 함께 쓸 무거운 자원도 job 하나로 - 상위가 만들어 하위마다 같은 객체를 넘김
    """

    #: `Setup` 완료 여부
    _ready = False
    #: `Setup` 전의 멤버 이름 - 다른 프로세스로 복사되는 범위, 없으면 전부
    _given: frozenset[str] | None = None

    def Setup(self) -> None:
        """model 처럼 무거운 멤버의 준비 - 프로세스마다 한 번 호출됨

        - 자신의 것만 준비 - 하위 job 은 이미 준비가 끝난 상태
        - 여기서 만드는 멤버는 `__init__` 에 선언 금지 - 프로세스 복사 대상이 됨
        """
        # 비어 있음 - 필요한 하위 클래스가 채움

    def Work(self, workspace: Path, *arg: Any, **kwarg: Any) -> Any:
        """입력 하나의 처리 - 하위 클래스가 정의

        결과를 대표하는 파일은 마지막에 쓰기 - 파일의 존재가 완료의 표시

        Args:
            workspace: 작업의 기준 폴더 - 아직 없을 수 있음

        Returns:
            상위 job 이 이어서 쓸 결과 - 최상위 job 의 반환값은 버려짐
        """
        raise NotImplementedError(
            f"{type(self).__name__}.Work is not implemented"
        )

    def __getstate__(self) -> dict[str, Any]:
        if self._given is None:
            return dict(self.__dict__)
        return {_k: _v for _k, _v in self.__dict__.items() if _k in self._given}
