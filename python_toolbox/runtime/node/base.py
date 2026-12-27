"""노드의 부모 `Base_Node` - 선언한 구조 <-> dict

파일, override, 참조를 모름
"""
from __future__ import annotations

from dataclasses import Field, dataclass, field, fields
from functools import cache
from typing import TYPE_CHECKING, Any, ClassVar, get_type_hints

from ..meta.convert import Fit, Plain

if TYPE_CHECKING:
    from typing_extensions import dataclass_transform
else:
    def dataclass_transform(**_: Any) -> Any:
        """타입 검사기 전용 표시의 대체 - `typing` 에는 3.11 부터 있음"""
        return lambda _cls: _cls


@dataclass_transform(field_specifiers=(field, Field))
class Base_Node:
    """field 선언만으로 dataclass 가 되는 노드

    선언
    - 고정된 key 는 field, 데이터마다 다른 key 는 `dict[str, X]`
    - 필수 값은 기본값 없이 선언
    - 여러 종류의 노드가 오는 slot 은 `dict` - 클래스 선택은 소비처
    - 다른 노드를 멤버로 가짐 - 멤버는 상위 노드를 모름
    - 상대 경로는 raw 그대로 보관 - 기준 폴더는 쓰는 쪽이 결정

    선언 타입
    - `str`, 숫자, `bool`, 다른 노드, `X | None`, `Any`
    - `list`, `tuple`, `set`, key 가 `str` 인 `dict`
    - `Path`, `datetime`, `date`, `time` - `To_dict` 는 `str` 로, `From_dict` 는 객체로
    - 배열, 이미지, mesh 는 선언 불가 - 파일로 따로 저장

    validation
    - build, 대입, `From_dict` 때 선언 타입으로 변환하고 검사
    - `append` 처럼 container 를 직접 고치는 변경은 검사 밖
    - 타입 밖의 조건은 `__post_init__` 에 - build, `From_dict` 때만 검사
    - `__post_init__` 은 여러 번 호출돼도 결과가 같아야 함

    `==` 는 클래스와 모든 field 값의 비교
    """

    #: field 이름 -> field - 하위 클래스마다 `dataclass` 가 채움
    __dataclass_fields__: ClassVar[dict[str, Field[Any]]]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """
        Raises:
            TypeError: 노드의 method 와 같은 field 이름
        """
        super().__init_subclass__(**kwargs)
        dataclass(cls)
        _fixed = {
            _n for _b in cls.__mro__[1:] for _n in vars(_b)
            if _n not in getattr(_b, "__dataclass_fields__", {})
        }
        for _f in fields(cls):
            if _f.name in _fixed:
                raise TypeError(
                    f"{cls.__name__}: '{_f.name}' is reserved, not a field name"
                )

    @classmethod
    @cache
    def Fields(cls) -> dict[str, Any]:
        """field 이름 -> 선언 타입"""
        _hints = get_type_hints(cls)
        return {_f.name: _hints[_f.name] for _f in fields(cls)}

    def __post_init__(self) -> None:
        """타입 밖의 조건 검사"""
        # 비어 있음 - 필요한 하위 클래스가 채움

    def __setattr__(self, name: str, value: Any) -> None:
        if name in self.Fields():
            value = Fit(self.Fields()[name], value, name)
        super().__setattr__(name, value)

    def Get_arg(self) -> dict[str, Any]:
        """이름 있는 인자로 넘길 field - `Model(**node.Get_arg())`

        Returns:
            field 이름 -> 값 - 멤버 노드도 객체 그대로
        """
        return {_name: getattr(self, _name) for _name in self.Fields()}

    def To_dict(self) -> dict[str, Any]:
        """기초 값만 담은 dict - `From_dict` 가 선언 타입으로 되돌림"""
        return {_n: Plain(getattr(self, _n)) for _n in self.Fields()}

    def From_dict(self, data: dict[str, Any]) -> None:
        """`data` 에 있는 key 의 field 만 override

        - 기존 멤버 노드는 객체를 유지하고 값만 변경
        - `dict` 는 같은 key, `list` 는 같은 순번의 노드를 유지
        - 실패하면 자기 field 는 복원, 먼저 바뀐 멤버의 값은 복원 없음

        Raises:
            TypeError: 선언에 없는 key, 선언 타입과 다른 값
            Exception: `__post_init__` 의 예외
        """
        _before = dict(self.__dict__)
        try:
            for _name, _value in data.items():
                if _name not in self.Fields():
                    raise TypeError(
                        f"{type(self).__name__} has no field '{_name}'"
                    )
                super().__setattr__(_name, Fit(
                    self.Fields()[_name], _value, _name, getattr(self, _name)
                ))
            self.__post_init__()
        except BaseException:
            self.__dict__.clear()
            self.__dict__.update(_before)
            raise
