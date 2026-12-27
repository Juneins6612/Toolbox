"""자식을 받는 클래스가 자식을 배치하는 방법 - 부품은 `Adapter`, 창은 `Window_Adapter`

상태 없음 - classmethod 만
"""

from __future__ import annotations

from typing import Any, ClassVar

from PySide6.QtWidgets import QMenuBar, QWidget


class Adapter:
    """자식을 받는 클래스 하나의 생성과 배치 - 하위 클래스가 `Add` 를 정의

    - adapter 가 있는 클래스만 자식을 받음
    - 직접 만든 부품은 클래스 속성 `ADAPTER` 로 지정
    """

    #: adapter 가 처리하는 단순 인자 -> 기본값(`vertical` 등) - 생성자에는 넘기지 않음
    ARGS: ClassVar[dict[str, Any]] = {}
    #: 자식의 `place` 에 허용하는 key
    PLACE: ClassVar[frozenset[str]] = frozenset()

    @classmethod
    def Make(cls, widget_cls: type, args: dict, own: dict, parent: QWidget | None) -> QWidget:
        """위젯을 생성하고 단순 인자를 적용

        Args:
            widget_cls: 생성할 클래스
            args: 생성자 인자 - 단순 인자는 제외
            own: 단순 인자 - `ARGS` 의 기본값에 받은 값을 덮은 것
            parent: Qt 부모 - None 이면 생성자에 넘기지 않음
        """
        _w = widget_cls(**args) if parent is None else widget_cls(**args, parent=parent)
        cls.Apply(_w, own)
        return _w

    @classmethod
    def Apply(cls, widget: QWidget, own: dict) -> None:
        """단순 인자를 위젯에 적용 - 단순 인자가 없는 클래스는 정의하지 않음

        Raises:
            TypeError, ValueError: 단순 인자의 잘못된 값 - 하위 클래스에서 발생
        """

    @classmethod
    def Add(cls, holder: QWidget, child: QWidget, title: str, place: dict) -> None:
        """자식 하나를 끝에 배치 - `place` 의 key 는 `PLACE` 로 이미 검사된 것

        Raises:
            ValueError: `place` 의 잘못된 값 - 하위 클래스에서 발생
        """
        raise NotImplementedError(f"{cls.__name__}.Add")

    @classmethod
    def Menu_bar(cls, holder: QWidget) -> QMenuBar:
        """메뉴 막대 - 처음 호출할 때 생성

        Raises:
            TypeError: 메뉴 막대를 넣을 수 없는 클래스
        """
        raise TypeError(f"{type(holder).__name__} has no place for a menu bar - needs a QLayout node")


class Window_Adapter(Adapter):
    """창 하나의 채울 자리 - 하위 클래스가 `Body`, `Padding` 을 정의

    창은 이미 만들어진 객체로 받음 - 다른 부품 안에 놓이지 않음
    """

    @classmethod
    def Body(cls, window: QWidget) -> QWidget:
        """부품을 채울 본문 위젯 - 없으면 만들어 창에 넣음"""
        raise NotImplementedError(f"{cls.__name__}.Body")

    @classmethod
    def Padding(cls, window: QWidget, body: QWidget) -> list[tuple[QWidget, str]]:
        """배치에 여백을 넣을 위젯과 그 여백의 토큰 이름 - 배치가 없는 위젯은 제외됨"""
        raise NotImplementedError(f"{cls.__name__}.Padding")
