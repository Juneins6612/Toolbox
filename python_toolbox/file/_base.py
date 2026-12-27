"""파일 처리기의 기반 - 실패의 종류, 결과, 설정 부모, 처리기 부모

- 입출력 실패는 종료 상태로 반환 - 판단은 호출하는 쪽
- 오류 표에 없는 예외는 그대로 전파
- 실패 로그는 `python_toolbox.file` logger - 파일 없음은 DEBUG, 나머지는 WARNING
- 파일 하나만 처리 - 내용에 적힌 다른 파일은 읽지 않음
- 저장은 항상 파일 전체 - 다른 프로그램이 바꾼 내용의 확인은 호출하는 쪽
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import auto
from pathlib import Path
from typing import Any, ClassVar, Generic, TypeVar

from ..runtime_status import Failure, Result, Runtime_Status

_D = TypeVar("_D")

_LOG = logging.getLogger("python_toolbox.file")

#: 임시 파일의 표시 - 확장자 앞에 추가(`a.tmp.json`), 확장자로 형식을 정하는 라이브러리용
TEMP_SUFFIX = ".tmp"


class File_Failure(Failure):
    """파일 입출력의 실패"""

    #: 읽을 파일 없음
    NOT_FOUND = auto()
    #: 권한 부족
    PERMISSION = auto()
    #: 형식에 맞지 않는 내용 - 문법, 인코딩
    PARSE = auto()
    #: 형식으로 표현할 수 없는 값
    UNSERIALIZABLE = auto()
    #: 그 밖의 OS 입출력 오류
    IO = auto()
    #: 처리기가 없는 확장자
    UNKNOWN_FORMAT = auto()


@dataclass(frozen=True)
class File_Result(Result, Generic[_D]):
    """입출력 결과

    Attributes:
        status: `Runtime_Status.OK` 또는 `File_Failure`
        reason: `<파일>: <예외 이름>: <메시지>`
        data: 읽은 값 - 쓰기, 실패면 None
    """

    data: _D = field(kw_only=True)

    def Unwrap(self) -> _D:
        """읽은 값 - 실패는 예외로 전환

        Raises:
            FileNotFoundError: 파일 없음
            ValueError: 형식에 맞지 않는 내용, 표현할 수 없는 값, 모르는 확장자
            OSError: 그 밖의 입출력 실패
        """
        if self.status == Runtime_Status.OK:
            return self.data
        _errors: dict[int, type[Exception]] = {
            File_Failure.NOT_FOUND: FileNotFoundError,
            File_Failure.PARSE: ValueError,
            File_Failure.UNSERIALIZABLE: ValueError,
            File_Failure.UNKNOWN_FORMAT: ValueError
        }
        raise _errors.get(self.status, OSError)(self.reason)


#: 모든 형식이 받는 scalar 의 타입 - `Path` 같은 다른 타입의 변환은 호출하는 쪽
BASIC = (str, int, float, bool, type(None))


class Unstorable(TypeError):
    """형식이 받을 수 없는 값 - 종료 상태는 읽기 `PARSE`, 쓰기 `UNSERIALIZABLE`"""


#: 모든 형식의 읽기 오류 표 - 예외 타입 -> 실패
_BASIC_READ: dict[type[BaseException], File_Failure] = {
    FileNotFoundError: File_Failure.NOT_FOUND,
    PermissionError: File_Failure.PERMISSION,
    OSError: File_Failure.IO,
    UnicodeDecodeError: File_Failure.PARSE,
    Unstorable: File_Failure.PARSE
}
#: 모든 형식의 쓰기 오류 표
_BASIC_WRITE: dict[type[BaseException], File_Failure] = {
    PermissionError: File_Failure.PERMISSION,
    OSError: File_Failure.IO,
    UnicodeEncodeError: File_Failure.UNSERIALIZABLE,
    Unstorable: File_Failure.UNSERIALIZABLE
}


@dataclass(frozen=True)
class File_Option:
    """읽기, 쓰기 설정의 부모 - 형식마다 상속해 모든 field 에 기본값과 함께 선언

    Attributes:
        enc: 인코딩
    """

    enc: str = "UTF-8"


class File_Process(ABC):
    """형식별 처리기의 부모 - 하위 클래스는 `Check`, `_Read`, `_Write`, 오류 표를 정의

    Attributes:
        OPTION: 이 형식의 설정 클래스
        READ_ERRORS: 형식별 읽기 오류 표 - 공통 표에 추가
        WRITE_ERRORS: 형식별 쓰기 오류 표 - 공통 표에 추가
    """

    OPTION: ClassVar[type[File_Option]] = File_Option
    READ_ERRORS: ClassVar[dict[type[BaseException], File_Failure]] = {}
    WRITE_ERRORS: ClassVar[dict[type[BaseException], File_Failure]] = {}

    @classmethod
    def Read_from(
        cls, file: Path, option: File_Option | None = None
    ) -> File_Result[Any]:
        """파일 읽기

        Args:
            file: 읽을 파일
            option: `OPTION` 의 설정 - 없으면 기본값

        Returns:
            읽은 값, 실패면 상태와 원인

        Raises:
            TypeError: 다른 형식의 설정
            Exception: 오류 표에 없는 예외
        """
        _option = cls._Chosen(option)
        try:
            _data = cls._Read(file, _option)
            cls.Check(_data)
            return File_Result(Runtime_Status.OK, data=_data)
        except Exception as _e:
            return cls._Fail(
                "read", file, _e, {**_BASIC_READ, **cls.READ_ERRORS}
            )

    @classmethod
    def Write_to(
        cls, file: Path, data: Any, option: File_Option | None = None
    ) -> File_Result[None]:
        """파일 쓰기 - 없는 폴더는 생성

        임시 파일에 쓴 뒤 이름 변경 - 실패하면 기존 파일 유지, 임시 파일 삭제

        Args:
            file: 쓸 파일
            data: 쓸 값
            option: `OPTION` 의 설정 - 없으면 기본값

        Returns:
            성공 여부, 실패면 상태와 원인

        Raises:
            TypeError: 다른 형식의 설정
            Exception: 오류 표에 없는 예외
        """
        _option = cls._Chosen(option)
        _temp = file.with_name(file.stem + TEMP_SUFFIX + file.suffix)
        try:
            cls.Check(data)
            file.parent.mkdir(parents=True, exist_ok=True)
            cls._Write(_temp, data, _option)
            _temp.replace(file)
            return File_Result(Runtime_Status.OK, data=None)
        except Exception as _e:
            return cls._Fail(
                "write", file, _e, {**_BASIC_WRITE, **cls.WRITE_ERRORS}
            )
        finally:
            _temp.unlink(missing_ok=True)

    @classmethod
    def Check(cls, value: Any, at: str = "") -> None:
        """형식이 받을 수 있는 값인지 검사 - 읽은 값과 쓸 값 모두, 바꾸지 않음

        Args:
            value: 읽은 값, 쓸 값
            at: 오류 메시지에 적을 위치

        Raises:
            Unstorable: 받을 수 없는 값
        """
        raise NotImplementedError(f"{cls.__name__}.Check is not implemented")

    @classmethod
    def _Check_basic(cls, value: Any, at: str) -> None:
        """scalar 하나의 검사 - 상속한 타입도 거절

        Raises:
            Unstorable: `BASIC` 밖의 타입
        """
        if type(value) not in BASIC:
            raise Unstorable(
                f"{at or 'value'}: cannot store {type(value).__name__}"
            )

    @classmethod
    def _Chosen(cls, option: File_Option | None) -> Any:
        """이 형식의 설정 - 없으면 기본값

        Raises:
            TypeError: 다른 형식의 설정
        """
        if option is None:
            return cls.OPTION()
        if not isinstance(option, cls.OPTION):
            raise TypeError(
                f"{cls.__name__}: expected {cls.OPTION.__name__}, "
                f"got {type(option).__name__}"
            )
        return option

    @classmethod
    def _Fail(
        cls, act: str, file: Path, error: Exception,
        table: dict[type[BaseException], File_Failure]
    ) -> File_Result[Any]:
        """예외를 로그에 남기고 결과로 변환 - 상태는 상속 순서로 가장 가까운 타입의 것

        Raises:
            Exception: `table` 에 없는 예외 - `error` 그대로
        """
        _status = next(
            (table[_t] for _t in type(error).__mro__ if _t in table), None
        )
        if _status is None:
            raise error
        _reason = f"{file}: {type(error).__name__}: {error}"
        if _status is File_Failure.NOT_FOUND:
            _LOG.debug("%s %s: %s", act, file, _status.name)
        else:
            _LOG.warning(
                "%s %s: %s - %s", act, file, _status.name, _reason,
                exc_info=error
            )
        return File_Result(_status, reason=_reason, data=None)

    @classmethod
    @abstractmethod
    def _Read(cls, file: Path, option: Any) -> Any:
        """형식별 읽기"""

    @classmethod
    @abstractmethod
    def _Write(cls, file: Path, data: Any, option: Any) -> None:
        """형식별 쓰기 - `file` 은 임시 파일의 경로"""
