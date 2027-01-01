"""Python 버전, OS 의 차이를 감춘 공통 기능 - 다른 모듈을 모름"""
from __future__ import annotations

import os
import sys
import time
from enum import auto
from pathlib import Path
from types import TracebackType

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        @staticmethod
        def _generate_next_value_(name, start, count, last_values):
            return name.lower()

# OS 별 파일 잠금 - `_Take` 는 한 번 시도한 결과, `_Free` 는 해제
if sys.platform == "win32":
    import msvcrt

    def _Take(fd: int) -> bool:
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:  # 점유와 다른 실패의 구분 불가
            return False
        return True

    def _Free(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _Take(fd: int) -> bool:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True

    def _Free(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


class Operating_System:
    """OS 판별"""

    class Name(StrEnum):
        """OS 이름 - `sys.platform` 의 `win32` 만 `windows` 로"""

        WINDOWS = auto()
        LINUX = auto()
        DARWIN = auto()

    #: 실행 중인 OS 의 이름
    THIS_STYLE = "windows" if sys.platform == "win32" else sys.platform

    @classmethod
    def Matches_os(cls, name: Operating_System.Name | str) -> bool:
        """실행 중인 OS 가 `name` 인지"""
        return cls.THIS_STYLE == name


class File_Lock:
    """파일 하나를 쓰는 프로세스 사이 배타 잠금 - `with` 로 사용

    - 막는 기준은 파일의 존재가 아닌 점유 - 프로세스가 종료되면 풀림
    - 잠금 파일 삭제 금지 - 새 파일에 다른 프로세스의 잠금이 중복됨

    Attributes:
        file: 잠금 파일 - 없으면 생성
        wait: 점유 중이면 해제까지 대기 - False 면 바로 `File_Lock.Held`
    """

    class Held(BlockingIOError):
        """다른 쪽이 점유 중인 잠금"""

    #: 대기 중 재시도 간격(초)
    RETRY_SEC = 0.05

    def __init__(self, file: str | Path, wait: bool = True) -> None:
        self.file = Path(file)
        self.wait = wait
        self._fd: int | None = None

    def __enter__(self) -> File_Lock:
        """
        Raises:
            File_Lock.Held: `wait` 가 False 이고 다른 쪽이 점유 중
        """
        self.file.parent.mkdir(parents=True, exist_ok=True)
        _fd = os.open(self.file, os.O_RDWR | os.O_CREAT)
        try:
            while not _Take(_fd):
                if not self.wait:
                    raise File_Lock.Held(f"{self.file}: held by another process")
                time.sleep(self.RETRY_SEC)
        except BaseException:
            os.close(_fd)
            raise
        self._fd = _fd
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None,
        trace: TracebackType | None
    ) -> None:
        if self._fd is None:
            return
        try:
            _Free(self._fd)
        finally:
            os.close(self._fd)
            self._fd = None
