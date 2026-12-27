"""편집기의 부모 `Editor_Base` 와 도구의 부모 `Draw_Tool`

편집 대상과 좌표의 차원 `D` 는 하위 클래스가 결정
"""

from __future__ import annotations

from typing import Any

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ._tool import Tool


class Draw_Tool:
    """포인터 조작을 처리하는 도구의 부모 - 결과는 편집기의 신호로 전달

    진행 중인 조작의 상태만 보관 - 편집 결과는 보관하지 않음
    """

    #: 이 클래스가 처리하는 도구 - 하나마다 툴바 버튼 하나
    TOOLS: tuple[Tool, ...] = ()

    def __init__(self, editor: Editor_Base) -> None:
        """
        Args:
            editor: 이 도구를 가진 편집기
        """
        self._e = editor

    def Press(self, point: tuple[float, ...]) -> None:
        """좌클릭 - `point` 는 캔버스 좌표 `(D,)`"""

    def Move(self, point: tuple[float, ...]) -> None:
        """포인터 이동 - 누르지 않은 동안에도 호출"""

    def Release(self, point: tuple[float, ...]) -> None:
        """좌클릭 해제"""

    def Right(self, point: tuple[float, ...]) -> None:
        """우클릭"""

    def Clear_transient(self) -> None:
        """진행 중인 조작과 미리보기를 취소"""

    def Busy(self) -> bool:
        """진행 중인 조작이 있는지"""
        return False

    def Build_options(self, row: QHBoxLayout) -> None:
        """옵션 위젯을 `row` 에 추가 - 이 도구를 선택한 동안만 표시"""


class Editor_Base(QWidget):
    """편집기의 부모 - 캔버스와 도구의 종류는 하위 클래스가 지정

    - 조작의 결과를 신호로만 알림 - 편집 결과와 되돌리기는 받는 쪽이 관리
    - 보기 상태는 선택한 도구가 없는 상태 - 처음과 `Set_view` 뒤
    - 신호의 마지막 인자는 출처 - 도구의 `key` 또는 `PICK`, `LASSO`

    Attributes:
        box: 상자 - `((2, D) 배열, 출처)`, 배열은 최소와 최대 꼭짓점
        vertices: 도형이나 획 - `((N, D) 배열, 닫힌 도형인지, 반경, 출처)`
        picked: 보기 상태의 클릭 - `((D,) 좌표, Shift 를 눌렀는지, 출처)`,
            Shift 는 선택에 추가하거나 제외하라는 뜻
        toolbar: 도구 버튼의 위젯 - 밖에서 배치할 때 사용
        options: 선택한 도구의 옵션 위젯 - 밖에서 배치할 때 사용
    """

    #: 툴바와 옵션을 배치할 수 있는 위치
    TOOLBAR_AT = ("top", "bottom", "left", "right")
    OPTIONS_AT = ("top", "bottom")

    #: 사용할 수 있는 도구 클래스 - 하위 클래스가 지정
    TOOL_TYPES: tuple[type[Draw_Tool], ...] = ()

    #: 보기 상태에서 발생한 신호의 출처
    PICK, LASSO = "pick", "lasso"

    #: 보기 상태로 돌아가는 버튼 - 도구가 하나라도 있을 때만 표시
    VIEW = Tool("view", "", "👁", "보기", "V", "고르기 - 클릭은 하나, 끌면 올가미")

    box      = Signal(object, str)
    vertices = Signal(object, bool, float, str)
    picked   = Signal(object, bool, str)

    def __init__(self, canvas: QWidget, tools: list[str], toolbar: str | None = "top",
                 options: str | None = "top", parent: QWidget | None = None) -> None:
        """
        Args:
            canvas: 캔버스 - 포인터 신호는 하위 클래스가 `_press` 등에 연결
            tools: 사용할 도구의 `key` - 비면 보기 전용
            toolbar: 툴바의 위치 - `TOOLBAR_AT` 중 하나, None 이면 배치하지 않음
            options: 옵션의 위치 - `OPTIONS_AT` 중 하나, None 이면 배치하지 않음

        Raises:
            ValueError: 모르거나 중복된 도구의 `key`, 모르는 위치
        """
        if toolbar is not None and toolbar not in self.TOOLBAR_AT:
            raise ValueError(f"toolbar must be one of {self.TOOLBAR_AT} or None - got {toolbar!r}")
        if options is not None and options not in self.OPTIONS_AT:
            raise ValueError(f"options must be one of {self.OPTIONS_AT} or None - got {options!r}")
        super().__init__(parent)
        self.canvas = canvas
        self._editable = True
        self._key: Any = None
        self._lasso: list[tuple[float, ...]] | None = None   # 보기 상태에서 누른 뒤의 경로
        self._current: str = ""
        self._tools: dict[str, Draw_Tool] = {}         # `key` -> 처리하는 도구
        self._declared: dict[str, Tool] = {}
        self._option_box: dict[int, QWidget] = {}       # 도구의 `id()` -> 옵션 위젯

        _known = {_t.key: _type for _type in self.TOOL_TYPES for _t in _type.TOOLS}
        _unknown = [_k for _k in tools if _k not in _known]
        if _unknown:
            raise ValueError(f"unknown tools {_unknown} - known {list(_known)}")
        if len(set(tools)) != len(tools):
            raise ValueError(f"duplicate tool keys - {tools}")
        _made: dict[type, Draw_Tool] = {}
        for _k in tools:
            _type = _known[_k]
            # `setdefault` 금지 - 매번 생성되어 단축키가 중복됨
            if _type not in _made:
                _made[_type] = _type(self)
            self._tools[_k] = _made[_type]
            self._declared[_k] = next(_t for _t in _type.TOOLS if _t.key == _k)

        self.toolbar = self._build_toolbar(tools, toolbar in ("left", "right"))
        self.options = self._build_options(_made.values())
        self._place(toolbar, options)
        _esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        _esc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        _esc.activated.connect(self._escape)
        self._sync()

    # ── 생성, 배치 ────────────────────────────────────────────────────────────
    def _place(self, toolbar: str | None, options: str | None) -> None:
        """캔버스 둘레에 툴바와 옵션을 배치 - 같은 위치면 한 줄에 툴바, 옵션 순서"""
        _lay = QVBoxLayout(self)
        _lay.setContentsMargins(0, 0, 0, 0)
        for _side in ("top", "middle", "bottom"):
            if _side == "middle":
                _mid = QHBoxLayout()
                _mid.setContentsMargins(0, 0, 0, 0)
                if toolbar == "left":
                    _mid.addWidget(self.toolbar)
                _mid.addWidget(self.canvas, stretch=1)
                if toolbar == "right":
                    _mid.addWidget(self.toolbar)
                _lay.addLayout(_mid, stretch=1)
                continue
            _row = [_w for _w, _at in ((self.toolbar, toolbar), (self.options, options)) if _at == _side]
            if _row:
                _line = QHBoxLayout()
                _line.setContentsMargins(0, 0, 0, 0)
                for _w in _row:
                    _line.addWidget(_w)
                _lay.addLayout(_line)

    def _build_toolbar(self, tools: list[str], vertical: bool) -> QWidget:
        """보기 버튼과 도구 버튼, 단축키를 생성

        `QButtonGroup` 의 exclusive 사용 금지 - 눌린 버튼을 코드로 해제할 수 없음
        """
        _bar = QWidget()
        _lay = QVBoxLayout(_bar) if vertical else QHBoxLayout(_bar)
        _lay.setContentsMargins(0, 0, 0, 0)
        self._buttons: dict[str, QToolButton] = {}
        _entries = [(self.VIEW, self.Set_view)] if tools else []
        _entries += [(self._declared[_k], lambda k=_k: self.Set_tool(k)) for _k in tools]
        for _t, _slot in _entries:
            _b = QToolButton()
            _b.setText(_t.icon)
            _b.setToolTip(_t.Tooltip())
            _b.setCheckable(True)
            _b.clicked.connect(lambda _c=False, s=_slot: s())
            _lay.addWidget(_b)
            self._buttons[_t.key] = _b
            if _t.shortcut:
                _sc = QShortcut(QKeySequence(_t.shortcut), self)
                _sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                _sc.activated.connect(_slot)
        _lay.addStretch(1)
        return _bar

    def _build_options(self, tools) -> QWidget:
        """도구마다 옵션 위젯을 하나씩 생성"""
        _host = QWidget()
        _lay = QHBoxLayout(_host)
        _lay.setContentsMargins(0, 0, 0, 0)
        for _tool in tools:
            _box = QWidget()
            _row = QHBoxLayout(_box)
            _row.setContentsMargins(0, 0, 0, 0)
            _tool.Build_options(_row)
            _lay.addWidget(_box)
            self._option_box[id(_tool)] = _box
        _lay.addStretch(1)
        return _host

    # ── 도구 ──────────────────────────────────────────────────────────────────
    def Tool(self) -> str:
        """선택한 도구의 `key` - 보기 상태면 빈 문자열"""
        return self._current

    def Set_tool(self, key: str) -> None:
        """도구를 선택 - 진행 중인 조작은 취소

        Raises:
            ValueError: 생성할 때 `tools` 로 받지 않은 `key`
        """
        if key not in self._tools:
            raise ValueError(f"tool not in use {key!r} - in use {list(self._tools)}")
        self._clear()
        self._current = key
        self._sync()

    def Set_view(self) -> None:
        """보기 상태로 변경 - 진행 중인 조작은 취소"""
        self._clear()
        self._current = ""
        self._sync()

    def _escape(self) -> None:
        """진행 중인 조작이 있으면 취소, 없으면 보기 상태로 변경"""
        if self._lasso is not None or any(_t.Busy() for _t in set(self._tools.values())):
            self._clear()
        else:
            self.Set_view()

    # ── 편집 대상 ─────────────────────────────────────────────────────────────
    def Aim(self, key: Any) -> None:
        """편집 대상을 지정 - 대상이 바뀌면 진행 중인 조작을 취소, 도구는 유지

        Args:
            key: 편집 대상(영상 등)의 식별자 - 이전 값과 비교만 함
        """
        if key != self._key:
            self._clear()
        self._key = key

    # ── 잠금 ──────────────────────────────────────────────────────────────────
    def setEnabled(self, on: bool) -> None:
        """편집만 허용하거나 금지 - 캔버스는 항상 활성 상태

        금지한 동안에도 확대, 이동, 하나를 고르는 클릭은 가능 - Shift 클릭과 올가미는 금지
        """
        self._editable = bool(on)
        if not self._editable:
            self._clear()
        self._sync()

    def isEnabled(self) -> bool:
        return self._editable

    # ── 포인터 - 하위 클래스가 캔버스의 신호를 연결 ───────────────────────────
    def _press(self, point: tuple[float, ...]) -> None:
        _tool = self._active()
        if _tool is not None:
            _tool.Press(point)
            return
        self._lasso = [point]

    def _move(self, point: tuple[float, ...]) -> None:
        _tool = self._active()
        if _tool is not None:
            _tool.Move(point)
        elif self._lasso is not None:
            self._lasso.append(point)
            if self._editable:
                self._show_lasso(self._lasso)

    def _release(self, point: tuple[float, ...], dragged: bool) -> None:
        """좌클릭 해제 - 보기 상태면 클릭은 `picked`, 드래그는 올가미로 `vertices`

        Args:
            point: 캔버스 좌표
            dragged: 드래그인지 - 캔버스가 판정
        """
        _tool = self._active()
        if _tool is not None:
            _tool.Release(point)
            return
        _path, self._lasso = self._lasso, None
        self._show_lasso(None)
        if _path is None:
            return                                      # Esc 등으로 이미 취소됨
        if dragged:
            if self._editable:                          # 올가미는 편집을 허용할 때만
                self.vertices.emit(np.asarray(_path + [point], dtype=float), True, 0.0, self.LASSO)
            return
        _toggle = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier)
        if _toggle and not self._editable:
            return
        self.picked.emit(_path[0], _toggle, self.PICK)

    def _right(self, point: tuple[float, ...]) -> None:
        _tool = self._active()
        if _tool is not None:
            _tool.Right(point)

    # ── 상태 ──────────────────────────────────────────────────────────────────
    def _active(self) -> Draw_Tool | None:
        """포인터를 처리할 도구 - 보기 상태이거나 편집을 금지했으면 None"""
        if not self._editable or not self._current:
            return None
        return self._tools[self._current]

    def _clear(self) -> None:
        """진행 중인 조작을 모두 취소 - 도구와 올가미"""
        self._lasso = None
        self._show_lasso(None)
        for _tool in set(self._tools.values()):
            _tool.Clear_transient()

    def _show_lasso(self, points: list[tuple[float, ...]] | None) -> None:
        """올가미의 경로를 표시 - None 이면 제거, 그리기는 하위 클래스가 정의"""

    def _sync(self) -> None:
        """툴바와 옵션을 현재 상태에 맞춤"""
        self.toolbar.setEnabled(self._editable)
        self.options.setEnabled(self._editable)
        for _k, _b in self._buttons.items():
            _b.setChecked(_k == (self._current or self.VIEW.key))
        _now = self._tools.get(self._current)
        for _tool in set(self._tools.values()):
            self._option_box[id(_tool)].setVisible(_tool is _now)
