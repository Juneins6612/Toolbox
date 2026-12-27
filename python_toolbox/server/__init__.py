"""서버 연결 - 구현 전의 뼈대, 인자와 반환은 구현하면서 결정"""
from __future__ import annotations

from ..system import Operating_System

__all__ = ["Server"]


class Server:
    """서버 연결 - 구현 전"""

    is_window: bool = Operating_System.Matches_os(
        Operating_System.Name.WINDOWS
    )

    @classmethod
    def Connect_to(cls) -> None:
        """서버에 연결

        Raises:
            NotImplementedError: 구현 전
        """
        raise NotImplementedError

    @classmethod
    def Disconnect_from(cls) -> None:
        """서버 연결 해제

        Raises:
            NotImplementedError: 구현 전
        """
        raise NotImplementedError
