"""설정 노드의 부모 `Config`"""
from __future__ import annotations

from dataclasses import MISSING, fields
from typing import Any

from .base import Base_Node


class Config(Base_Node):
    """모든 field 에 기본값이 있는 노드

    - 저장한 설정은 값이 모두 채워진 상태 - 읽은 dict 로 바로 build
    - CLI 로 바꿀 값은 기본값에 있어야 함 - `dict` 의 원소도 기본값에 선언
    - 무거운 모듈(model 등)과 다른 파일에 선언 - 설정의 import 에 딸려 오지 않게
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """
        Raises:
            TypeError: 기본값 없는 field
        """
        super().__init_subclass__(**kwargs)
        for _f in fields(cls):
            if _f.default is MISSING and _f.default_factory is MISSING:
                raise TypeError(
                    f"{cls.__name__}: field '{_f.name}' has no default"
                )
