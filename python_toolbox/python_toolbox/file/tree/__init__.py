"""중첩된 dict, list 를 그대로 담는 형식 - 부모 `Tree_Process` 와 JSON, YAML"""
from __future__ import annotations

from typing import Any

from .._base import File_Process, Unstorable


class Tree_Process(File_Process):
    """scalar 와 그것들의 dict, list 를 담는 형식의 부모 - dict 의 key 는 `str` 만"""

    @classmethod
    def Check(cls, value: Any, at: str = "") -> None:
        """안쪽 원소까지 검사 - 하위 클래스의 재정의도 안쪽 값마다 호출됨"""
        if type(value) is dict:
            for _k, _v in value.items():
                if type(_k) is not str:
                    raise Unstorable(
                        f"{at or 'value'}: key {_k!r} is not a text"
                    )
                cls.Check(_v, f"{at}.{_k}" if at else _k)
        elif type(value) is list:
            for _i, _v in enumerate(value):
                cls.Check(_v, f"{at}[{_i}]")
        else:
            cls._Check_basic(value, at)
