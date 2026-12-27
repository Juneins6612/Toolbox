"""파일 하나 <-> 값 - 확장자로 처리기 선택

새 형식은 `File_Process` 를 상속해 `FILE_PROCESS` 에 추가, 설정이 있으면 `File_Option` 도 상속
추가는 모듈 최상위에서 - 다른 프로세스는 import 로만 같은 dict 를 가짐
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ._base import (
    TEMP_SUFFIX,
    File_Failure,
    File_Option,
    File_Process,
    File_Result,
    Unstorable,
)
from ._csv import Csv, Csv_Option
from .tree import Tree_Process
from .tree._json import Json, Json_Option
from .tree._yaml import Yaml, Yaml_Option

__all__ = [
    "FILE_PROCESS", "TEMP_SUFFIX",
    "Csv_Option", "File_Failure", "File_Option", "File_Process", "File_Result",
    "Json_Option", "Read_from", "Tree_Process", "Unstorable", "Write_to",
    "Yaml_Option"
]

#: 소문자 확장자(`.json`) -> 처리기
FILE_PROCESS: dict[str, type[File_Process]] = {
    ".csv": Csv,
    ".json": Json,
    ".yaml": Yaml,
    ".yml": Yaml
}


def Read_from(
    file: str | Path, option: File_Option | None = None
) -> File_Result[Any]:
    """확장자의 처리기로 읽기 - 인자, 반환은 `File_Process.Read_from`

    모르는 확장자는 `UNKNOWN_FORMAT`

    Raises:
        TypeError: 다른 형식의 설정
    """
    _file = Path(file)
    _process = FILE_PROCESS.get(_file.suffix.lower())
    if _process is None:
        return _Unknown("read", _file)
    return _process.Read_from(_file, option)


def Write_to(
    file: str | Path, data: Any, option: File_Option | None = None
) -> File_Result[None]:
    """확장자의 처리기로 쓰기 - 인자, 반환은 `File_Process.Write_to`

    모르는 확장자는 `UNKNOWN_FORMAT`

    Raises:
        TypeError: 다른 형식의 설정
    """
    _file = Path(file)
    _process = FILE_PROCESS.get(_file.suffix.lower())
    if _process is None:
        return _Unknown("write", _file)
    return _process.Write_to(_file, data, option)


def _Unknown(act: str, file: Path) -> File_Result[Any]:
    """모르는 확장자의 결과 - 로그와 원인은 다른 실패와 같은 모양"""
    return File_Process._Fail(
        act, file, ValueError(f"unknown file extension '{file.suffix}'"),
        {ValueError: File_Failure.UNKNOWN_FORMAT}
    )
