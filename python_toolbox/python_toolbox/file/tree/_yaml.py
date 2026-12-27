"""YAML 처리기"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .._base import File_Failure, File_Option
from . import Tree_Process


class Basic_Loader(yaml.SafeLoader):
    """날짜 모양의 값도 `str` 로 읽는 loader"""


Basic_Loader.yaml_implicit_resolvers = {
    _first: [_r for _r in _rules if _r[0] != "tag:yaml.org,2002:timestamp"]
    for _first, _rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


class _Smart_Dumper(yaml.SafeDumper):
    def represent_sequence(self, tag, sequence, flow_style=None):
        if all(not isinstance(v, (dict, list, tuple)) for v in sequence):
            flow_style = True
        return super().represent_sequence(tag, sequence, flow_style=flow_style)


@dataclass(frozen=True)
class Yaml_Option(File_Option):
    """
    Attributes:
        indent: 들여쓰기 칸 수
    """

    indent: int = 4


class Yaml(Tree_Process):
    """YAML 파일 <-> 값 - 원소가 모두 scalar 인 list 는 한 줄로 쓰기"""

    OPTION = Yaml_Option
    READ_ERRORS = {yaml.YAMLError: File_Failure.PARSE}
    WRITE_ERRORS = {yaml.YAMLError: File_Failure.UNSERIALIZABLE}

    @classmethod
    def _Read(cls, file: Path, option: Yaml_Option) -> Any:
        with file.open(encoding=option.enc) as _f:
            return yaml.load(_f, Basic_Loader)

    @classmethod
    def _Write(cls, file: Path, data: Any, option: Yaml_Option) -> None:
        with file.open(mode="w", encoding=option.enc) as _f:
            yaml.dump(
                data, _f, indent=option.indent, sort_keys=False, allow_unicode=True,
                Dumper=_Smart_Dumper
            )
