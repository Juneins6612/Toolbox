"""table 의 열 선언 - 선언과 값의 검사, 표시할 문자열, 정렬 key

열 하나의 선언은 dict
- `name` : 열 이름 - 필수, 중복 금지
- `type` : `bool`, `int`, `float`, `str`, `color` - 필수
- `editable` : 사용자가 편집할 수 있는지 - 기본 False, `color` 는 편집 불가
- `width` : 폭의 비율(양의 정수) 또는 `content` - 기본은 다른 열의 평균 비율
- `format` : 표시에만 쓰는 Python format spec(`,`, `.1%`, `.4f`) - `int`, `float`, `str` 만

`content` 는 헤더와 표시된 값 중 넓은 쪽에 맞춤 - 남은 폭을 비율로 나눔
`color` 의 값은 0 ~ 1 의 `(r, g, b)` - 문자열 없이 배경색으로 표시
"""

from __future__ import annotations

from typing import Any

#: 폭을 내용에 맞추는 `width`
CONTENT = "content"

#: `type` -> 값의 Python 자료형
_TYPES: dict[str, type] = {"bool": bool, "int": int, "float": float, "str": str, "color": tuple}

#: 필수 key
_REQUIRED = ("name", "type")

#: 선택 key -> 기본값
_OPTIONAL: dict[str, Any] = {"editable": False, "width": None, "format": None}

#: `format` 을 허용하는 `type`
_FORMATTED = ("int", "float", "str")


def Check_names(titles: list[str], names) -> None:
    """`names` 가 모두 있는 열인지 검사

    Args:
        titles: 표의 모든 열 이름
        names: 검사할 열 이름

    Raises:
        KeyError: 없는 열 이름
    """
    _lost = sorted(set(names) - set(titles))
    if _lost:
        raise KeyError(f"unknown columns {_lost} - have {titles}")


def Check_columns(columns: list[dict]) -> list[dict]:
    """열 선언을 검사하고 빠진 선택 key 를 채운 사본

    Args:
        columns: 열 선언 - 표시하는 순서

    Raises:
        ValueError: 빠지거나 모르는 key, 중복된 `name`, 모르는 `type`,
            `type` 에 맞지 않는 `format`, 편집을 허용한 `color`
        TypeError: bool 이 아닌 `editable`, 문자열이 아닌 `format`,
            양의 정수도 `content` 도 아닌 `width`
    """
    _out: list[dict] = []
    _seen: set[str] = set()
    for _at, _col in enumerate(columns):
        _missing = [_k for _k in _REQUIRED if _k not in _col]
        if _missing:
            raise ValueError(f"column {_at}: missing keys {_missing}")
        _unknown = set(_col) - set(_REQUIRED) - set(_OPTIONAL)
        if _unknown:
            raise ValueError(f"column {_col['name']!r}: unknown keys {sorted(_unknown)}")
        if _col["name"] in _seen:
            raise ValueError(f"duplicate column name {_col['name']!r}")
        if _col["type"] not in _TYPES:
            raise ValueError(f"column {_col['name']!r}: unknown type {_col['type']!r} - "
                             f"known {list(_TYPES)}")
        _full = {**_OPTIONAL, **_col}
        if not isinstance(_full["editable"], bool):
            raise TypeError(f"column {_col['name']!r}: editable must be bool - got {_full['editable']!r}")
        _w = _full["width"]
        if _w is not None and _w != CONTENT and (type(_w) is not int or _w <= 0):
            raise TypeError(f"column {_col['name']!r}: width must be a positive int or {CONTENT!r} - got {_w!r}")
        _Check_format(_full)
        if _full["type"] == "color" and _full["editable"]:
            raise ValueError(f"column {_col['name']!r}: color is not editable")
        _seen.add(_col["name"])
        _out.append(_full)
    return _out


def _Check_format(column: dict) -> None:
    """`format` 을 `type` 의 기본값에 적용해 검사 - 없으면 통과

    Raises:
        TypeError: 문자열이 아닌 `format`
        ValueError: `format` 을 허용하지 않는 `type`, `type` 에 맞지 않는 spec
    """
    _spec = column["format"]
    if _spec is None:
        return
    if not isinstance(_spec, str):
        raise TypeError(f"column {column['name']!r}: format must be text - got {_spec!r}")
    if column["type"] not in _FORMATTED:
        raise ValueError(f"column {column['name']!r}: format only for {list(_FORMATTED)} - got {column['type']}")
    try:
        format(Blank(column), _spec)
    except ValueError as _e:
        raise ValueError(f"column {column['name']!r}: format {_spec!r} does not fit {column['type']} - {_e}") from _e


def Check_value(column: dict, value: Any) -> None:
    """값이 열의 `type` 과 맞는지 검사 - None 은 빈 값으로 항상 허용

    - 자료형이 정확히 같아야 함 - `int` 열에 bool 은 금지
    - `float` 열의 int 만 예외 - JSON 등에서 `1.0` 이 `1` 로 저장될 수 있음

    Raises:
        TypeError: 다른 자료형
        ValueError: 원소가 셋이 아니거나 0 ~ 1 을 벗어난 `color`
    """
    if value is None:
        return
    if column["type"] == "color":
        _Check_color(column, value)
        return
    _want = _TYPES[column["type"]]
    if type(value) is not _want and not (_want is float and type(value) is int):
        raise TypeError(f"column {column['name']!r} is {column['type']} - "
                        f"got {value!r} ({type(value).__name__})")


def _Check_color(column: dict, value: Any) -> None:
    """0 ~ 1 의 숫자 셋인 tuple 인지 검사

    Raises:
        TypeError: tuple 이 아닌 값, 숫자가 아닌 원소 - bool 도 금지
        ValueError: 원소가 셋이 아니거나 0 ~ 1 을 벗어남
    """
    if type(value) is not tuple or any(type(_c) not in (int, float) for _c in value):
        raise TypeError(f"column {column['name']!r} is color - got {value!r}")
    if len(value) != 3 or any(not 0 <= _c <= 1 for _c in value):
        raise ValueError(f"column {column['name']!r} is color (r, g, b) in 0 .. 1 - got {value!r}")


def Text(column: dict, value: Any) -> str:
    """값 -> 표시할 문자열 - None 과 `color` 는 빈 문자열"""
    if value is None or column["type"] == "color":
        return ""
    return str(value) if column["format"] is None else format(value, column["format"])


def Blank(column: dict) -> Any:
    """열의 `type` 의 기본값 - `False`, `0`, `0.0`, `""`, `()`"""
    return _TYPES[column["type"]]()


def Order(column: dict, value: Any) -> tuple[bool, Any]:
    """값 -> 정렬 key - None 은 뒤로

    None 끼리는 비교할 수 없어 `type` 의 기본값으로 대체
    """
    if value is None:
        return (True, Blank(column))
    return (False, value)
