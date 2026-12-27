"""도구의 선언 `Tool` - 편집기가 툴바 버튼, 툴팁, 단축키를 만드는 데 사용"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tool:
    """도구 하나의 선언

    Attributes:
        key: 식별자 - `brush`, `box` 등
        group: 그룹 이름 - 현재는 동작에 영향 없음, 그룹과 무관하게 도구는 하나만 선택
        icon: 툴바 버튼의 문자열
        label: 표시용 이름 - 툴팁의 제목
        shortcut: 단축키 - 빈 문자열이면 없음
        tip: 툴팁의 본문
    """

    key:      str
    group:    str
    icon:     str
    label:    str
    shortcut: str = ""
    tip:      str = ""

    def Tooltip(self) -> str:
        """툴바 버튼의 툴팁 - 이름, 본문, 단축키"""
        _body = f"{self.label} - {self.tip}" if self.tip else self.label
        return f"{_body}  [{self.shortcut}]" if self.shortcut else _body
