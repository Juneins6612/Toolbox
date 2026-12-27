"""파일에 따로 저장되는 데이터의 노드 `Payload_Node`"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ...file import Read_from, Write_to
from .base import Base_Node


class Payload_Node(Base_Node):
    """필요할 때 읽는 데이터 하나 - 이미지, mesh, 표

    - dict 에는 field 만 포함 - 데이터는 제외
    - 폴더는 `Read`, `Write` 때 인자로 받음
    - 외부에서 바뀐 파일은 감지하지 않음 - `Write` 는 확인 없이 교체, 필요한 확인은 소비처가
    - 형식은 확장자로 결정 - `file` 의 `FILE_PROCESS`

    Attributes:
        file: 파일 이름
    """

    file: str | None = None

    # 타입 annotation 금지 - field 로 등록됨
    _data = None  # type: Any
    _loaded = False

    @property
    def data(self) -> Any:
        """메모리의 데이터

        Raises:
            RuntimeError: 읽기 전, 쓴 뒤
        """
        if not self._loaded:
            raise RuntimeError(
                f"{type(self).__name__} ({self.file}): "
                "data not loaded - call Read()"
            )
        return self._data

    @data.setter
    def data(self, value: Any) -> None:
        self._data, self._loaded = value, True

    @property
    def loaded(self) -> bool:
        """데이터가 메모리에 있는지"""
        return self._loaded

    def Read(self, folder: str | Path, file: str | None = None) -> None:
        """파일을 메모리로 load

        Args:
            folder: 폴더
            file: 파일 이름 - 주면 `self.file` 도 변경, 없으면 `self.file`

        Raises:
            ValueError: 파일 이름 없음, 모르는 확장자
            Exception: 읽기 실패 - `File_Result.Unwrap` 과 같음
        """
        _name = self._Name(file)
        self.data = Read_from(Path(folder) / _name).Unwrap()
        self.file = _name

    def Write(self, folder: str | Path, file: str | None = None) -> None:
        """파일에 쓰고 메모리를 비움 - 실패하면 데이터 유지

        Args:
            folder: 폴더
            file: 파일 이름 - 주면 `self.file` 도 변경, 없으면 `self.file`

        Raises:
            RuntimeError: 메모리에 데이터 없음
            ValueError: 파일 이름 없음, 모르는 확장자
            Exception: 쓰기 실패 - `File_Result.Unwrap` 과 같음
        """
        _name = self._Name(file)
        Write_to(Path(folder) / _name, self.data).Unwrap()
        self.file, self._data, self._loaded = _name, None, False

    def _Name(self, file: str | None) -> str:
        _name = file or self.file
        if not _name:
            raise ValueError(f"{type(self).__name__}: no file name")
        return _name
