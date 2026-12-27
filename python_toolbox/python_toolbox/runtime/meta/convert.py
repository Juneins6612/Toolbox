"""값 변환 - 기초 값 <-> 선언 타입의 값, `Fit` 과 `Plain` 이 한 쌍

- 기초 값은 `str`, 숫자, `bool`, `None` 과 그것들의 `list`, `dict`
- 노드는 `From_dict`, `To_dict` 를 가진 타입 - 안쪽의 변환은 그 타입이 맡음
- `str` 로 저장되는 타입의 추가는 `_TEXT` 에만
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time
from pathlib import Path
from types import NoneType, UnionType
from typing import Any, Union, get_args, get_origin

#: 선언 타입 -> 허용하는 값의 타입 - `X | None`, `Any`, 노드는 `Fit` 에서 처리
_ACCEPT: dict[type, tuple[type, ...]] = {
    int: (int,), float: (int, float), str: (str,), bool: (bool,),
    dict: (dict,), list: (list,), tuple: (list, tuple), set: (list, set)
}
#: `str` 로 저장되는 타입 -> (`str` -> 객체, 객체 -> `str`)
#: 하위 타입을 먼저 - `datetime` 다음에 `date`
_TEXT: dict[type, tuple[Callable[[str], Any], Callable[[Any], str]]] = {
    Path: (Path, Path.as_posix),
    datetime: (datetime.fromisoformat, datetime.isoformat),
    date: (date.fromisoformat, date.isoformat),
    time: (time.fromisoformat, time.isoformat)
}


def Fit(hint: Any, value: Any, at: str, old: Any = None) -> Any:
    """기초 값 -> 선언 타입의 값 - container 는 안쪽 원소까지

    노드 slot 에 온 dict 는 `old` 의 노드에 override, 없으면 새 노드로 build

    Args:
        hint: 선언 타입
        value: 변환할 값
        at: 오류 메시지에 적을 위치
        old: 기존 값 - `dict` 는 같은 key, `list` 는 같은 순번의 노드를 재사용

    Raises:
        TypeError: 선언과 다른 타입의 값
        TypeError: 지원하지 않는 선언 - Enum, `A | B`, key 가 `str` 이 아닌 `dict`
    """
    _args = tuple(_a for _a in get_args(hint) if _a is not NoneType)
    if get_origin(hint) in (Union, UnionType) and len(_args) == 1:
        return None if value is None else Fit(_args[0], value, at, old)
    if hint is Any:
        return value
    _kind = get_origin(hint) or hint
    if _kind in _TEXT:
        return _From_text(_kind, value, at)
    _node = hasattr(_kind, "From_dict")
    if not _node and (
        _kind not in _ACCEPT
        or (_kind is dict and _args and _args[0] is not str)
    ):
        raise TypeError(f"{at}: unsupported type {hint}")
    if _node and isinstance(value, dict):
        try:
            if type(old) is not _kind:
                return _kind(**value)
            old.From_dict(value)
            return old
        except TypeError as _e:
            raise TypeError(f"{at}: {_e}") from _e
    _accept = (_kind,) if _node else _ACCEPT[_kind]
    _given = type(value)
    # `bool` 은 `int` 의 하위 클래스 - 숫자 field 에서 제외
    if not issubclass(_given, _accept) or (_given is bool and int in _accept):
        raise TypeError(
            f"{at}: expected {_kind.__name__}, got {_given.__name__}"
        )
    if _node:
        return value
    if not _args:
        return _kind(value)
    if _kind is dict:
        _old = old if isinstance(old, dict) else {}
        return {
            Fit(str, _k, f"{at} key"): Fit(
                _args[1], _v, f"{at}.{_k}", _old.get(_k)
            ) for _k, _v in value.items()}

    _fixed = _kind is tuple and _args[-1] is not Ellipsis
    if _fixed and len(value) != len(_args):
        raise TypeError(f"{at}: expected {len(_args)} items, got {len(value)}")
    _old = old if isinstance(old, (list, tuple)) else ()
    return _kind(
        Fit(
            _args[_i if _fixed else 0], _v, f"{at}[{_i}]",
            _old[_i] if _i < len(_old) else None
        ) for _i, _v in enumerate(value))


def _From_text(kind: type, value: Any, at: str) -> Any:
    """`_TEXT` 의 타입으로 변환 - 이미 그 타입이면 그대로

    Raises:
        TypeError: 읽을 수 없는 문자열, 다른 타입의 값
    """
    if isinstance(value, str):
        try:
            return _TEXT[kind][0](value)
        except ValueError as _e:
            raise TypeError(
                f"{at}: cannot read '{value}' as {kind.__name__}"
            ) from _e
    # `datetime` 은 `date` 의 하위 클래스 - 시각이 조용히 버려지지 않게 거절
    if not isinstance(value, kind) or (
        kind is date and isinstance(value, datetime)
    ):
        raise TypeError(
            f"{at}: expected {kind.__name__}, got {type(value).__name__}"
        )
    return value


def Plain(value: Any) -> Any:
    """선언 타입의 값 -> 기초 값 - container 는 안쪽 원소까지

    - 노드는 `dict`, `_TEXT` 의 타입은 `str`, `tuple` 과 `set` 은 `list`(`set` 은 정렬)
    - 모르는 타입은 그대로 - 저장할 수 있는지는 저장하는 쪽이 검사
    """
    if hasattr(type(value), "To_dict"):
        return value.To_dict()
    for _kind, (_, _to_text) in _TEXT.items():
        if isinstance(value, _kind):
            return _to_text(value)
    if isinstance(value, dict):
        return {_k: Plain(_v) for _k, _v in value.items()}
    if isinstance(value, set):
        return sorted(map(Plain, value), key=repr)
    if isinstance(value, (list, tuple)):
        return [Plain(_v) for _v in value]
    return value
