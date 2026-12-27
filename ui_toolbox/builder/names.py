"""만든 객체를 key 로 찾는 묶음 `Names`

창에는 `items`, `link`, `action`, 자식을 받는 부품에는 `items`, `action`
"""

from __future__ import annotations

from typing import Any


def Check_key(key: Any, where: str) -> None:
    """속성 이름이 될 수 있는 key 인지 검사 - `_` 로 시작 금지

    Raises:
        ValueError: 될 수 없는 key
    """
    if not isinstance(key, str) or not key.isidentifier() or key.startswith("_"):
        raise ValueError(f"{where}: key must be an identifier not starting with '_' - got {key!r}")


def Attach(owner: object, kinds: tuple[str, ...], where: str) -> None:
    """`owner` 에 빈 묶음을 속성으로 추가

    Raises:
        KeyError: 이미 있는 이름(Qt 메서드 등)과 겹침
    """
    for _kind in kinds:
        if hasattr(owner, _kind):
            raise KeyError(f"{where}: {_kind!r} clashes with a {type(owner).__name__} name")
        setattr(owner, _kind, Names())


class Names:
    """key -> 객체의 묶음

    속성으로 접근 `page.items.records`, 경로로 찾기 `page.items.Find("records.table")`
    """

    def __init__(self) -> None:
        self.__dict__["_keys"] = []

    def Put(self, key: str, value: Any, where: str = "") -> None:
        """객체 하나를 추가

        Args:
            where: 오류 메시지에 붙일 위치

        Raises:
            KeyError: 이미 있는 key, `Names` 의 메서드와 같은 이름
        """
        if key in self.__dict__ or hasattr(type(self), key):
            raise KeyError(f"{where}: duplicate key or Names method name {key!r}")
        self.__dict__[key] = value
        self._keys.append(key)

    def Keys(self) -> list[str]:
        """모든 key - 추가한 순서"""
        return list(self._keys)

    def Find(self, path: str) -> Any:
        """경로의 객체 - 이 묶음에서 시작해 `items` 를 따라 안쪽으로만 찾음

        Args:
            path: `.` 으로 연결한 key

        Raises:
            KeyError: 빈 경로, 없는 key, 경로 중간에 `items` 가 없는 객체
        """
        _parts = path.split(".")
        _names = self
        for _at, _part in enumerate(_parts):
            if _part not in _names._keys:
                raise KeyError(f"{path!r}: no key {_part!r} - have {_names._keys}")
            _obj = _names.__dict__[_part]
            if _at == len(_parts) - 1:
                return _obj
            _names = getattr(_obj, "items", None)
            if not isinstance(_names, Names):
                raise KeyError(f"{path!r}: {'.'.join(_parts[:_at + 1])} is not a container")
        raise KeyError(f"empty path {path!r}")

    def __setattr__(self, key: str, value: Any) -> None:
        raise AttributeError("use Put() - it checks duplicates")
