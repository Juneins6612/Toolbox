"""문자열을 읽고 쓰는 control - `str` 은 텍스트와 경로, `list[str]` 은 그 목록

- 입력란이 비면 값은 None
- `value_changed` 는 입력을 마칠 때만 - 내용이 그대로면 발생하지 않음
"""

from __future__ import annotations

import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QToolButton, QWidget


def _join(values: list | None, separator: str) -> str:
    """목록 -> 입력란의 텍스트 - None 은 빈 문자열"""
    return "" if values is None else separator.join(str(_v) for _v in values)


def _split(text: str, separator: str) -> list[str] | None:
    """입력란의 텍스트 -> 목록 - 빈 항목은 제외, 모두 비면 None"""
    _parts = [_s.strip() for _s in text.split(separator) if _s.strip()]
    return _parts or None


class _Line_text(QLineEdit):
    """한 줄 입력란의 부모 - 텍스트 <-> 값의 변환은 하위 클래스"""

    value_changed = Signal(object)

    def __init__(self, placeholder: str, parent: QWidget | None) -> None:
        super().__init__(parent)
        self._last = ""
        self.setPlaceholderText(placeholder)
        self.editingFinished.connect(self._commit)

    def _commit(self) -> None:
        if self.text() == self._last:
            return
        self._last = self.text()
        self.value_changed.emit(self.Value())

    def _show(self, text: str) -> None:
        """입력란의 텍스트 변경 - 신호 없음"""
        self._last = text
        self.blockSignals(True)
        self.setText(text)
        self.blockSignals(False)


class Str_Text(_Line_text):
    """문자열 하나

    Attributes:
        value_changed: 바뀐 문자열 또는 None
    """

    def __init__(self, default: str | None = None, placeholder: str = "",
                 parent: QWidget | None = None) -> None:
        """
        Args:
            default: 초기값
            placeholder: 입력란이 비었을 때의 안내
        """
        super().__init__(placeholder, parent)
        self.Set_value(default)

    def Value(self) -> str | None:
        return self.text() or None

    def Set_value(self, value) -> None:
        self._show("" if value is None else str(value))


class List_Text(_Line_text):
    """문자열의 목록 - 한 줄에 구분자로 나눠 입력

    Attributes:
        value_changed: 바뀐 목록 또는 None
    """

    def __init__(self, default: list[str] | None = None, separator: str = ",",
                 parent: QWidget | None = None) -> None:
        """
        Args:
            default: 초기값
            separator: 구분자
        """
        self._separator = separator
        super().__init__("", parent)
        self.Set_value(default)

    def Value(self) -> list[str] | None:
        return _split(self.text(), self._separator)

    def Set_value(self, value) -> None:
        self._show(_join(value, f"{self._separator} "))


class _Browse_text(QWidget):
    """한 줄 입력란과 찾기 버튼의 부모 - 대화상자, 텍스트 <-> 값의 변환은 하위 클래스

    대화상자는 마지막 경로의 폴더에서 열림
    """

    def __init__(self, tip: str, placeholder: str, parent: QWidget | None) -> None:
        """
        Args:
            tip: 찾기 버튼의 툴팁
            placeholder: 입력란이 비었을 때의 안내
        """
        super().__init__(parent)
        self._last = ""
        self._start = ""
        _lay = QHBoxLayout(self)
        _lay.setContentsMargins(0, 0, 0, 0)
        self._edit = QLineEdit()
        self._edit.setPlaceholderText(placeholder)
        _lay.addWidget(self._edit, stretch=1)
        _browse = QToolButton()
        _browse.setText("📁")
        _browse.setToolTip(tip)
        _lay.addWidget(_browse)

        _browse.clicked.connect(self._browse)
        self._edit.editingFinished.connect(self._commit)

    def _pick(self) -> str:
        """대화상자에서 고른 것을 입력란의 텍스트로 - 취소면 빈 문자열"""
        raise NotImplementedError(f"{type(self).__name__}._pick")

    def _paths(self) -> list[str]:
        """입력란의 경로 목록"""
        raise NotImplementedError(f"{type(self).__name__}._paths")

    def _remember(self) -> None:
        """대화상자의 시작 폴더를 첫 경로의 폴더로 변경 - 입력란이 비면 그대로"""
        _paths = self._paths()
        if _paths:
            _first = _paths[0]
            self._start = _first if os.path.isdir(_first) else os.path.dirname(_first)

    def _browse(self) -> None:
        _picked = self._pick()
        if _picked:
            self._edit.setText(_picked)
            self._commit()

    def _commit(self) -> None:
        # `editingFinished` 는 focus 만 옮겨도 발생 - 내용이 그대로면 무시
        _text = self._edit.text()
        if _text == self._last:
            return
        self._last = _text
        self._remember()
        self.value_changed.emit(self.Value())

    def _show(self, text: str) -> None:
        """입력란의 텍스트 변경 - 신호 없음"""
        self._last = text
        self._edit.blockSignals(True)
        self._edit.setText(text)
        self._edit.blockSignals(False)
        self._remember()


class Path_Text(_Browse_text):
    """경로 하나 - 이미 있는 폴더나 파일

    Attributes:
        value_changed: 바뀐 경로 또는 None
    """

    value_changed = Signal(object)

    def __init__(self, default: str | None = None, mode: str = "dir",
                 file_filter: str = "", placeholder: str = "",
                 parent: QWidget | None = None) -> None:
        """
        Args:
            default: 초기값
            mode: `"dir"` 은 폴더, `"file"` 은 파일
            file_filter: 파일 대화상자의 필터 - `"YAML (*.yaml *.yml)"`
            placeholder: 입력란이 비었을 때의 안내

        Raises:
            ValueError: 모르는 `mode`
        """
        if mode not in ("dir", "file"):
            raise ValueError(f"mode must be 'dir' or 'file' - got {mode!r}")
        self._mode = mode
        self._filter = file_filter
        super().__init__("디렉터리 선택" if mode == "dir" else "파일 선택", placeholder, parent)
        self.Set_value(default)

    def _pick(self) -> str:
        if self._mode == "file":
            return QFileDialog.getOpenFileName(
                self, "파일 선택", self._start, self._filter)[0]
        return QFileDialog.getExistingDirectory(self, "디렉터리 선택", self._start)

    def _paths(self) -> list[str]:
        _v = self.Value()
        return [] if _v is None else [_v]

    def Value(self) -> str | None:
        return self._edit.text().strip() or None

    def Set_value(self, value) -> None:
        self._show("" if value is None else str(value))


class Paths_Text(_Browse_text):
    """이미 있는 파일의 경로 목록 - 입력란에는 `os.pathsep` 으로 연결

    Attributes:
        value_changed: 바뀐 목록 또는 None
    """

    value_changed = Signal(object)

    def __init__(self, default: list[str] | None = None, file_filter: str = "",
                 placeholder: str = "", parent: QWidget | None = None) -> None:
        """
        Args:
            default: 초기값
            file_filter: 대화상자의 필터 - `"YAML (*.yaml *.yml)"`
            placeholder: 입력란이 비었을 때의 안내
        """
        self._filter = file_filter
        super().__init__("파일 여럿 선택", placeholder, parent)
        self.Set_value(default)

    def _pick(self) -> str:
        return os.pathsep.join(QFileDialog.getOpenFileNames(
            self, "파일 여럿 선택", self._start, self._filter)[0])

    def _paths(self) -> list[str]:
        return self.Value() or []

    def Value(self) -> list[str] | None:
        return _split(self._edit.text(), os.pathsep)

    def Set_value(self, value) -> None:
        self._show(_join(value, os.pathsep))
