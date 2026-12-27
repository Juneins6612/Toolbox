"""CSV 처리기"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ._base import File_Failure, File_Option, File_Process, Unstorable


@dataclass(frozen=True)
class Csv_Option(File_Option):
    """
    Attributes:
        delimiter: 열 구분자
        fieldnames: 쓸 열의 이름과 순서 - 없으면 첫 행의 key
    """

    delimiter: str = ","
    fieldnames: list[str] | None = None


class Csv(File_Process):
    """CSV 파일 <-> 행 dict 의 list - 첫 줄이 열 이름"""

    OPTION = Csv_Option
    READ_ERRORS = {csv.Error: File_Failure.PARSE}
    #: `ValueError` 는 열 이름에 없는 key
    WRITE_ERRORS = dict.fromkeys(
        (csv.Error, ValueError), File_Failure.UNSERIALIZABLE
    )

    @classmethod
    def Check(cls, value: Any, at: str = "") -> None:
        """행 dict 의 list 인지 검사 - 행의 값은 scalar 만

        Raises:
            Unstorable: 행의 list 가 아님, scalar 가 아닌 값
        """
        if type(value) is not list:
            raise Unstorable("value: expected a list of rows")
        for _i, _row in enumerate(value):
            if type(_row) is not dict:
                raise Unstorable(f"[{_i}]: expected a dict")
            for _k, _v in _row.items():
                cls._Check_basic(_v, f"[{_i}].{_k}")

    @classmethod
    def _Read(cls, file: Path, option: Csv_Option) -> list[dict[str, Any]]:
        with file.open(encoding=option.enc, newline="") as _f:
            return list(csv.DictReader(_f, delimiter=option.delimiter))

    @classmethod
    def _Write(
        cls, file: Path, data: list[dict[str, Any]], option: Csv_Option
    ) -> None:
        _fields = option.fieldnames or (list(data[0]) if data else [])
        with file.open(mode="w", encoding=option.enc, newline="") as _f:
            _writer = csv.DictWriter(
                _f, fieldnames=_fields, delimiter=option.delimiter
            )
            _writer.writeheader()
            _writer.writerows(data)
