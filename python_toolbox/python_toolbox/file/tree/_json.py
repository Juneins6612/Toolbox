"""JSON 처리기"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .._base import File_Failure, File_Option
from . import Tree_Process


@dataclass(frozen=True)
class Json_Option(File_Option):
    """
    Attributes:
        indent: 들여쓰기 칸 수
    """

    indent: int = 4


class Json(Tree_Process):
    """JSON 파일 <-> 값"""

    OPTION = Json_Option
    READ_ERRORS = {json.JSONDecodeError: File_Failure.PARSE}

    @classmethod
    def _Read(cls, file: Path, option: Json_Option) -> Any:
        with file.open(encoding=option.enc) as _f:
            return json.load(_f)

    @classmethod
    def _Write(cls, file: Path, data: Any, option: Json_Option) -> None:
        with file.open(mode="w", encoding=option.enc) as _f:
            json.dump(data, _f, indent=option.indent, ensure_ascii=False)
