"""창과 부품이 함께 쓰는 함수 - 이름 -> 클래스, 클래스 -> adapter, 객체 생성"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from PySide6 import QtWidgets
from PySide6.QtWidgets import QWidget

from ..component import COMPONENTS, PAGES
from ..component._adapter import Adapter
from ._qt import TABLE

#: PySide6 의 클래스를 뜻하는 이름의 prefix
_QT = "qt_"


@contextmanager
def At(where: str, build: bool = False) -> Iterator[None]:
    """블록 안의 예외에 설정에서의 위치를 붙여 같은 종류로 다시 발생

    Args:
        where: 메시지에 붙일 위치
        build: 생성자의 호출인지 - PySide6 는 모르는 인자에 `AttributeError` 를 발생,
            True 면 `TypeError` 로 변경
    """
    try:
        yield
    except KeyError as _e:
        raise KeyError(f"{where}: {_e.args[0]}") from _e
    except ValueError as _e:
        raise ValueError(f"{where}: {_e}") from _e
    except TypeError as _e:
        raise TypeError(f"{where}: {_e}") from _e
    except AttributeError as _e:
        if not build:
            raise
        raise TypeError(f"{where}: {_e}") from _e


# ── 찾기 ─────────────────────────────────────────────────────────────────────
def Find(name: str) -> type:
    """`object_type` 의 클래스 - `COMPONENTS` 의 부품, `qt_` 로 시작하면 Qt 클래스

    Raises:
        TypeError: 문자열이 아닌 이름
        KeyError: 없는 이름
    """
    if not isinstance(name, str):
        raise TypeError(f"class must be str - got {name!r}")
    if name.startswith(_QT):
        _cls = getattr(QtWidgets, name[len(_QT):], None)
        if not isinstance(_cls, type):
            raise KeyError(f"not in PySide6 QtWidgets: {name!r}")
        return _cls
    if name not in COMPONENTS:
        raise KeyError(f"not in COMPONENTS: {name!r}")
    return COMPONENTS[name]


def Find_at(name: str, where: str) -> type:
    """`Find` 와 같음 - 오류 메시지에 위치 `where` 를 추가"""
    with At(where):
        return Find(name)


def Find_page(name: str, where: str) -> type:
    """`PAGES` 의 popup page 클래스 - 오류 메시지에 위치 `where` 를 추가

    Raises:
        KeyError: 없는 이름
    """
    if name not in PAGES:
        raise KeyError(f"{where}: not in PAGES: {name!r}")
    return PAGES[name]


def Is_class(name: str) -> bool:
    """클래스 이름인지 - Qt 클래스, 부품, popup page"""
    return (isinstance(getattr(QtWidgets, name, None), type)
            or name in COMPONENTS or name in PAGES)


def Adapter_of(cls: type) -> type[Adapter] | None:
    """클래스의 adapter - `ADAPTER` 속성, 없으면 `_qt` 의 `TABLE`

    None 은 자식을 받지 않는 클래스
    """
    _own = getattr(cls, "ADAPTER", None)
    if _own is not None:
        return _own
    return next((TABLE[_base] for _base in cls.__mro__ if _base in TABLE), None)


# ── 생성 ─────────────────────────────────────────────────────────────────────
def Split(adapter: type[Adapter] | None, args: dict, where: str) -> tuple[dict, dict]:
    """설정의 `args` 를 생성자 인자와 adapter 의 단순 인자로 분리

    Returns:
        (생성자 인자, 단순 인자) - 없는 단순 인자는 `ARGS` 의 기본값

    Raises:
        ValueError: `args` 의 `parent` - 부모는 builder 가 지정
    """
    if "parent" in args:
        raise ValueError(f"{where}.args: parent is set by the builder - remove it")
    _names = adapter.ARGS if adapter is not None else {}
    _rest = {_k: _v for _k, _v in args.items() if _k not in _names}
    _own = {**_names, **{_k: _v for _k, _v in args.items() if _k in _names}}
    return _rest, _own


def Make(cls: type, args: dict, where: str, parent: QWidget | None) -> QWidget:
    """부품 하나를 생성 - adapter 가 있으면 `Adapter.Make` 로

    Raises:
        ValueError: `args` 의 `parent`, 단순 인자의 잘못된 값
        TypeError: 위젯도 Qt 배치도 아닌 클래스, 생성자가 받지 않는 인자
    """
    _adapter = Adapter_of(cls)
    if _adapter is None and not issubclass(cls, QWidget):
        raise TypeError(f"{where}: items class must be a widget or layout - got {cls.__name__}")
    _rest, _own = Split(_adapter, args, where)
    with At(f"{where}: cannot build {cls.__name__}({args})", build=True):
        if _adapter is None:
            return cls(**_rest) if parent is None else cls(**_rest, parent=parent)
        return _adapter.Make(cls, _rest, _own, parent)
