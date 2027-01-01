"""여러 파일과 CLI 인자를 dict 하나로 모으는 `Meta` - 값의 선언 타입을 모름"""
from __future__ import annotations

import copy
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml

from ...file import Read_from
from ...file.tree._yaml import Basic_Loader

__all__ = ["Meta"]

#: 파일 참조 하나 - (경로)
_FILE = re.compile(r"\$\{file@([^${}]+)\}")
#: 주소 참조 하나 - (상위 층 수만큼의 점, 주소)
_REF = re.compile(r"\$\{(\.*)([^${}]+)\}")
#: 글자 그대로의 표기 `$${` 가 아닌 `${`
_OPEN = re.compile(r"(?<!\$)\$\{")

#: `Meta` 의 dict 안 위치 - dict 의 key, list 의 순번
_Place = tuple[Any, ...]


class Meta:
    """기본값에 파일과 CLI 인자를 차례로 병합한 dict

    override 우선순위는 호출 차례 - 나중 것이 우선

    주소
    - key 를 `.` 로 연결 - list 원소는 주소 없음

    참조 `${...}` - 값을 다른 곳에서 가져옴
    - 참조 하나가 값 전체 - 문자열에 섞인 `${root}/out` 은 실패
    - `${file@<경로>}` 는 파일의 내용 - 읽을 때 그 내용으로 바뀜
        상대 경로의 기준은 적힌 파일의 폴더, CLI 인자는 실행 폴더
    - `${a.b}` 는 최상위, `${.x}` 는 같은 층, `${..x}` 는 한 층 위 기준의 주소
        `Get` 때 대상의 값으로 바뀜 - 대상이 나중에 바뀌어도 새 값

    제약
    - 글자 그대로의 `${` 는 `$${` 로 표기 - `Get` 결과는 `${`
    - `${...}` 의 해석은 `Load`, `Override` 로 들어온 값만
    - YAML 은 `1e-3` 을 문자열로 읽음 - `1.0e-3`, `0.001` 로 표기
    - `Get` 결과를 읽은 설정 파일에 되쓰기 금지 - 참조가 값으로 바뀜
    """

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        """
        Args:
            data: 기본값 - 이미 정해진 값이라 `${...}` 도 글자 그대로
        """
        self._data: dict[str, Any] = _Literal(data or {})

    def Load(self, file: str | Path) -> None:
        """파일로 override - dict 는 key 단위 병합, 나머지는 값 전체 교체

        기본값에 없던 key 는 추가

        Raises:
            TypeError: 파일의 최상위가 dict 아님
            ValueError: `${file@...}` 의 순환, 모르는 확장자
            Exception: 읽기 실패 - `File_Result.Unwrap` 과 같음
        """
        _data = _Opened(Path(file).resolve(), ())
        if not isinstance(_data, dict):
            raise TypeError(f"{file}: expected a mapping, got {type(_data).__name__}")
        self._data = _Merged(self._data, _data)

    def Override(self, texts: Iterable[str]) -> None:
        """CLI 인자 `주소=값` 으로 override - 하나라도 실패하면 전부 취소

        - 병합 방식은 `Load` 와 같음
        - 없던 key 는 실패 - 파일의 원소가 생략한 key 도 포함

        Args:
            texts: `주소=값` 목록 - 값은 YAML

        Raises:
            ValueError: `주소=값` 형태가 아님, 없는 주소, YAML 오류
            Exception: `${file@...}` 의 읽기 실패 - `Load` 와 같음
        """
        _all = copy.deepcopy(self._data)
        for _text in texts:
            _address, _equal, _value = _text.partition("=")
            if not _address or not _equal:
                raise ValueError(f"'{_text}': expected 'address=value'")
            *_path, _last = _address.split(".")
            _box: Any = _all
            for _key in _path:
                _box = _box.get(_key) if isinstance(_box, dict) else None
            if not isinstance(_box, dict) or _last not in _box:
                raise ValueError(f"{_address}: no such address")
            try:
                _new = yaml.load(_value, Basic_Loader)
            except yaml.YAMLError as _e:
                raise ValueError(f"{_address}: cannot read the value '{_value}'") from _e
            if isinstance(_new, dict):
                _Known(_box[_last], _new, _address)
            _box[_last] = _Merged(_box[_last], _Expanded(_new, Path.cwd(), ()))
        self._data = _all

    def Get(self, address: str = "") -> Any:
        """참조를 대상의 값으로 바꾼 복사본

        Args:
            address: 주소 - 비면 전체

        Raises:
            ValueError: 없는 주소, 대상 없는 참조, 순환 참조, 문자열에 섞인 참조
        """
        _goal = tuple(address.split(".")) if address else ()
        return self._Solved(*self._Found(_goal, ()))

    def _Found(
        self, goal: _Place, seen: tuple[_Place, ...]
    ) -> tuple[Any, _Place, tuple[_Place, ...]]:
        """`goal` 의 `(값, 실제 위치, 거쳐 온 참조)` - 경로 중간의 참조도 추적"""
        _value: Any = self._data
        _here: _Place = ()
        for _key in goal:
            _found = (
                isinstance(_value, dict) and _key in _value
                or isinstance(_value, list) and isinstance(_key, int)
            )
            if not _found:
                raise ValueError(f"{_Text(goal)}: no such address")
            _value, _here = _value[_key], (*_here, _key)
            if isinstance(_value, str) and _OPEN.search(_value):
                _value, _here, seen = self._Followed(_value, _here, seen)
        return _value, _here, seen

    def _Followed(
        self, text: str, at: _Place, seen: tuple[_Place, ...]
    ) -> tuple[Any, _Place, tuple[_Place, ...]]:
        """`at` 에 있는 참조의 대상 - 반환은 `_Found` 와 같음"""
        _match = _REF.fullmatch(text)
        if _match is None:
            raise ValueError(f"{_Text(at)}: '{text}' - a reference must be the whole value")
        if at in seen:
            raise ValueError(f"{_Text(at)}: '{text}' refers back to itself")
        _up = len(_match[1])
        if _up > len(at):
            raise ValueError(f"{_Text(at)}: '{text}' goes above the top")
        try:
            return self._Found(
                (*(at[:-_up] if _up else ()), *_match[2].split(".")),
                (*seen, at)
            )
        except ValueError as _e:
            raise ValueError(f"{_Text(at)}: cannot resolve '{text}' - {_e}") from _e

    def _Solved(self, value: Any, at: _Place, seen: tuple[_Place, ...]) -> Any:
        """안쪽 참조까지 대상의 값으로 바꾼 복사본"""
        if isinstance(value, str):
            if _OPEN.search(value):
                return self._Solved(*self._Followed(value, at, seen))
            return value.replace("$${", "${")
        if isinstance(value, dict):
            return {_k: self._Solved(_v, (*at, _k), seen) for _k, _v in value.items()}
        if isinstance(value, list):
            return [self._Solved(_v, (*at, _i), seen) for _i, _v in enumerate(value)]
        return copy.deepcopy(value)


def _Opened(file: Path, above: tuple[Path, ...]) -> Any:
    """파일의 값 - 안쪽 `${file@...}` 도 그 파일의 값으로 바뀜

    Args:
        above: 이 파일을 참조한 상위 파일들 - 순환 검사용
    """
    if file in above:
        raise ValueError(f"{file}: refers back to itself")
    return _Expanded(Read_from(file).Unwrap(), file.parent, (*above, file))


def _Expanded(value: Any, folder: Path, above: tuple[Path, ...]) -> Any:
    """`${file@...}` 가 파일의 값으로 바뀐 `value` - 상대 경로는 `folder` 기준"""
    if isinstance(value, str):
        _match = _FILE.fullmatch(value)
        return value if _match is None else _Opened(
            (folder / _match[1]).resolve(), above
        )
    if isinstance(value, dict):
        return {_k: _Expanded(_v, folder, above) for _k, _v in value.items()}
    return (
        [_Expanded(_v, folder, above) for _v in value]
        if isinstance(value, list) else value
    )


def _Literal(value: Any) -> Any:
    """`Get` 때 원래 값이 되도록 `${` 를 `$${` 로 표기한 복사본"""
    if isinstance(value, str):
        return value.replace("${", "$${")
    if isinstance(value, dict):
        return {_k: _Literal(_v) for _k, _v in value.items()}
    if isinstance(value, list):
        return [_Literal(_v) for _v in value]
    return copy.deepcopy(value)


def _Merged(old: Any, new: Any) -> Any:
    """둘 다 dict 면 key 단위 병합, 아니면 `new`"""
    if isinstance(old, dict) and isinstance(new, dict):
        return {**old, **{_k: _Merged(old.get(_k), _v) for _k, _v in new.items()}}
    return new


def _Known(old: Any, new: dict[str, Any], at: str) -> None:
    """`new` 의 key 가 모두 `old` 에 있는지 검사

    Raises:
        ValueError: `old` 에 없는 key
    """
    for _k, _v in new.items() if isinstance(old, dict) else ():
        if _k not in old:
            raise ValueError(f"{at}.{_k}: no such address")
        if isinstance(_v, dict):
            _Known(old[_k], _v, f"{at}.{_k}")


def _Text(place: _Place) -> str:
    return ".".join(map(str, place))
