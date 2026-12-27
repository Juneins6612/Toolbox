"""table 의 model - 행 dict 의 목록을 열 선언에 따라 제공

- 원본 행 번호 : 받은 목록에서의 번호 - 정렬, 필터와 무관
- 표시 행 번호 : 정렬, 필터를 적용한 화면에서의 번호
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor

from ._column import Blank, Check_columns, Check_value, Order, Text

_ROOT = QModelIndex()   # 계층이 없는 표 - 부모 index 는 항상 이것

#: 오른쪽으로 정렬해 표시하는 `type`
_NUMBERS = ("int", "float")


@lru_cache(maxsize=8)
def Pattern(text: str) -> re.Pattern:
    """필터 문자열 -> 정규식 - 부분 일치, 대소문자 무시

    `*` 는 0 자 이상, `?` 는 한 자. 행마다 호출되어 결과를 캐시
    """
    _src = re.escape(text).replace(r"\*", ".*").replace(r"\?", ".")
    return re.compile(_src, re.IGNORECASE | re.DOTALL)


class Table_Model(QAbstractTableModel):
    """행 dict 의 목록을 열 선언에 따라 제공하는 model

    - 정렬과 필터는 표시만 변경 - 원본 행의 순서는 그대로
    - 여러 열로 정렬 가능 - 빈 값은 방향과 무관하게 항상 뒤
    - 선택은 원본 행을 따라감 - `Set_rows` 와 필터로 숨겨진 행은 해제
    - 열 선언에 없는 key 도 행에 보관 - 표시만 하지 않음

    `_order` 는 표시 행 번호 -> 원본 행 번호, `_where` 는 그 반대
    `_sort` 는 `(열 번호, 내림차순인지)` 의 목록 - 앞이 우선, 비면 원본 순서

    Attributes:
        edited: 사용자가 편집한 값 - `(원본 행 번호, 열 이름, 새 값)`
    """

    edited = Signal(int, str, object)

    def __init__(self, columns: list[dict], parent=None) -> None:
        """
        Args:
            columns: 열 선언 - `Check_columns` 로 검사
        """
        super().__init__(parent)
        self._columns = Check_columns(columns)
        self._rows: list[dict] = []
        self._filter = ""
        self._sort: list[tuple[int, bool]] = []
        self._order: list[int] = []
        self._where: dict[int, int] = {}

    # ── 행 ────────────────────────────────────────────────────────────────────
    def _check(self, row: dict) -> dict:
        """열 선언에 있는 key 의 값을 검사한 사본"""
        for _col in self._columns:
            Check_value(_col, row.get(_col["name"]))
        return dict(row)

    def Columns(self) -> list[dict]:
        """열 선언의 사본 - 빠진 선택 key 는 기본값"""
        return [dict(_c) for _c in self._columns]

    def Rows(self) -> list[dict]:
        """모든 행의 사본 - 원본 순서"""
        return [dict(_r) for _r in self._rows]

    def Row(self, at: int) -> dict:
        """원본 행 번호 `at` 의 행 - 사본"""
        return dict(self._rows[at])

    def Set_rows(self, rows: list[dict]) -> None:
        """모든 행을 교체 - 정렬과 필터는 유지

        Raises:
            TypeError, ValueError: 열의 `type` 과 맞지 않는 값 - 기존 행은 그대로
        """
        _checked = [self._check(_r) for _r in rows]
        self.beginResetModel()
        self._rows = _checked
        self._set_order(self._ordered())
        self.endResetModel()

    def Update_rows(self, changes: dict[int, dict]) -> None:
        """일부 행을 교체 - 하나라도 잘못되면 모두 그대로

        Args:
            changes: 원본 행 번호 -> 새 행

        Raises:
            IndexError: 없는 원본 행 번호
            TypeError, ValueError: 열의 `type` 과 맞지 않는 값
        """
        _lost = sorted(_at for _at in changes if not 0 <= _at < len(self._rows))
        if _lost:
            raise IndexError(f"no rows at {_lost} - have {len(self._rows)}")
        _checked = {_at: self._check(_r) for _at, _r in changes.items()}
        for _at, _r in _checked.items():
            self._rows[_at] = _r
        self._refresh()

    def Extend(self, rows: list[dict]) -> None:
        """원본의 끝에 행을 추가 - 표시 위치는 현재의 정렬과 필터에 따름

        Raises:
            TypeError, ValueError: 열의 `type` 과 맞지 않는 값 - 기존 행은 그대로
        """
        self._rows += [self._check(_r) for _r in rows]
        self._refresh()

    # ── 정렬, 필터 ────────────────────────────────────────────────────────────
    def Source(self, at: int) -> int:
        """표시 행 번호 -> 원본 행 번호 - 범위 밖이면 `-1`"""
        return self._order[at] if 0 <= at < len(self._order) else -1

    def Shown(self, at: int) -> int:
        """원본 행 번호 -> 표시 행 번호 - 표시되지 않으면 `-1`"""
        return self._where.get(at, -1)

    def _set_order(self, order: list[int]) -> None:
        """`_order` 와 `_where` 를 함께 변경"""
        self._order = order
        self._where = {_at: _r for _r, _at in enumerate(order)}

    def _rank(self, column: int) -> int:
        """열의 정렬 우선순위 - 0 부터, 정렬에 쓰지 않으면 `-1`"""
        return next((_i for _i, (_c, _) in enumerate(self._sort) if _c == column), -1)

    def _value(self, at: int, column: int) -> Any:
        return self._rows[at].get(self._columns[column]["name"])

    def _matches(self, at: int) -> bool:
        """원본 행 번호 `at` 의 행이 필터와 일치하는지 - 표시되는 문자열로 비교"""
        if not self._filter:
            return True
        _pat = Pattern(self._filter)
        return any(_pat.search(Text(_c, self._rows[at].get(_c["name"]))) for _c in self._columns)

    def _ordered(self, keep: set[int] | None = None) -> list[int]:
        """필터와 정렬을 적용한 원본 행 번호의 목록

        우선순위가 낮은 열부터 안정 정렬 - 값이 모두 같은 행은 원본 순서

        Args:
            keep: 필터와 일치하는 원본 행 번호 - 없으면 직접 필터를 적용
        """
        _order = sorted(keep) if keep is not None else [_at for _at in range(len(self._rows)) if self._matches(_at)]
        for _col, _desc in reversed(self._sort):
            _c = self._columns[_col]
            # 내림차순에서도 빈 값은 뒤 - 값이 있는 행만 정렬
            _full = [_at for _at in _order if self._value(_at, _col) is not None]
            _empty = [_at for _at in _order if self._value(_at, _col) is None]
            _full.sort(key=lambda _at: Order(_c, self._value(_at, _col)), reverse=_desc)
            _order = _full + _empty
        return _order

    def _refresh(self) -> None:
        """현재의 행, 필터, 정렬을 표시에 반영 - 선택은 원본 행을 따라감

        `layoutChanged` 로 행 수 변경 금지 - Qt 는 추가, 삭제 알림으로만 허용
        """
        _keep = {_at for _at in range(len(self._rows)) if self._matches(_at)}
        _row = len(self._order) - 1
        while _row >= 0:                                # 숨길 행 - 뒤에서부터 연속 구간마다
            if self._order[_row] in _keep:
                _row -= 1
                continue
            _end = _row
            while _row >= 0 and self._order[_row] not in _keep:
                _row -= 1
            self.beginRemoveRows(_ROOT, _row + 1, _end)
            del self._order[_row + 1:_end + 1]
            self.endRemoveRows()
        _new = sorted(_keep - set(self._order))
        if _new:                                        # 새로 표시할 행 - 끝에 추가한 뒤 정렬
            _end = len(self._order)
            self.beginInsertRows(_ROOT, _end, _end + len(_new) - 1)
            self._order += _new
            self.endInsertRows()
        self.layoutAboutToBeChanged.emit()
        _old = self.persistentIndexList()
        _was = [(self.Source(_i.row()), _i.column()) for _i in _old]
        self._set_order(self._ordered(_keep))
        self.changePersistentIndexList(_old, [self.index(self._where[_at], _col) for _at, _col in _was])
        self.layoutChanged.emit()

    def Filter(self, text: str) -> None:
        """필터 문자열을 변경 - 문법은 `Pattern`, 빈 문자열이면 모든 행"""
        self._filter = text
        self._refresh()

    def sort(self, column: int, order=Qt.SortOrder.AscendingOrder) -> None:
        """열 하나로 정렬 - 다른 열의 정렬은 해제

        Args:
            column: 열 번호 - 음수면 원본 순서
            order: 정렬 방향
        """
        self._set_sort([] if column < 0
                       else [(column, order == Qt.SortOrder.DescendingOrder)])

    def Cycle(self, column: int, keep: bool = False) -> None:
        """열의 정렬을 다음 상태로 변경 - 없음 -> 오름차순 -> 내림차순 -> 없음

        Args:
            column: 열 번호
            keep: 다른 열의 정렬을 유지하는지 - 새로 추가된 열은 우선순위가 가장 낮음
        """
        _rank = self._rank(column)
        _was = self._sort[_rank][1] if _rank >= 0 else None   # None = 없음
        _next = {None: False, False: True, True: None}[_was]
        _chain = [_x for _x in self._sort if _x[0] != column] if keep else []
        if _next is not None:
            # 이미 정렬에 쓰던 열은 우선순위 유지
            _at = _rank if _rank >= 0 else len(_chain)
            _chain.insert(min(_at, len(_chain)), (column, _next))
        self._set_sort(_chain)

    def _set_sort(self, chain: list[tuple[int, bool]]) -> None:
        self._sort = chain
        self._refresh()
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, self.columnCount() - 1)

    # ── Qt model 의 재정의 ────────────────────────────────────────────────────
    def rowCount(self, parent=_ROOT) -> int:
        return 0 if parent.isValid() else len(self._order)

    def columnCount(self, parent=_ROOT) -> int:
        return 0 if parent.isValid() else len(self._columns)

    def headerData(self, section: int, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole or orientation != Qt.Orientation.Horizontal:
            return None
        _name = self._columns[section]["name"]
        _rank = self._rank(section)
        if _rank < 0:
            return _name
        _arrow = "▼" if self._sort[_rank][1] else "▲"
        _nth = "" if len(self._sort) == 1 else str(_rank + 1)   # 여러 열일 때만 우선순위
        return f"{_name} {_arrow}{_nth}"

    def flags(self, index: QModelIndex):
        _f = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if not index.isValid():
            return _f
        _c = self._columns[index.column()]
        if _c["type"] == "bool":
            # 체크박스로 표시 - None 은 해당 없는 행이라 체크박스 없음
            if _c["editable"] and self._value(self.Source(index.row()), index.column()) is not None:
                return _f | Qt.ItemFlag.ItemIsUserCheckable
            return _f
        return _f | Qt.ItemFlag.ItemIsEditable if _c["editable"] else _f

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        _c = self._columns[index.column()]
        _value = self._value(self.Source(index.row()), index.column())
        if _c["type"] == "bool":
            if role != Qt.ItemDataRole.CheckStateRole or _value is None:
                return None
            return Qt.CheckState.Checked if _value else Qt.CheckState.Unchecked
        if _c["type"] == "color":
            if role != Qt.ItemDataRole.BackgroundRole or _value is None:
                return None
            return QColor.fromRgbF(*_value)
        if role == Qt.ItemDataRole.DisplayRole:
            return Text(_c, _value)
        if role == Qt.ItemDataRole.TextAlignmentRole and _c["type"] in _NUMBERS:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        if role == Qt.ItemDataRole.EditRole:
            # 열의 `type` 으로 변환 - Qt 가 값의 자료형으로 편집 위젯을 결정
            return Blank(_c) if _value is None else type(Blank(_c))(_value)
        return None

    def setData(self, index: QModelIndex, value, role=Qt.ItemDataRole.EditRole) -> bool:
        if not index.isValid():
            return False
        _c = self._columns[index.column()]
        if _c["type"] == "bool":
            if role != Qt.ItemDataRole.CheckStateRole:
                return False
            value = Qt.CheckState(value) == Qt.CheckState.Checked
        elif role != Qt.ItemDataRole.EditRole:
            return False
        Check_value(_c, value)
        _row = self._rows[self.Source(index.row())]
        if _row.get(_c["name"]) == value:
            return False
        _row[_c["name"]] = value
        self.dataChanged.emit(index, index)
        self.edited.emit(self.Source(index.row()), _c["name"], value)
        return True

    # ── 내보내기용 ────────────────────────────────────────────────────────────
    def Titles(self) -> list[str]:
        """열 이름 - 헤더의 정렬 표시는 제외"""
        return [_c["name"] for _c in self._columns]

    def Line(self, at: int) -> list[str]:
        """원본 행 번호 `at` 의 행 - 열마다 표에 표시되는 문자열"""
        return [Text(_c, self._rows[at].get(_c["name"])) for _c in self._columns]
