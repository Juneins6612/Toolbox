"""tree 보기 `Tree_View` - JSON 형식의 문서 하나를 key, 값 두 열로 표시

행이 적어 별도의 model 없이 `QTreeWidget` 을 상속
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem, QWidget

#: 항목의 값을 보관하는 role - 더블클릭 신호로 보내는 값
_VALUE = Qt.ItemDataRole.UserRole


def _count(value: dict | list) -> str:
    """원소 수의 표기 - dict 는 `{n}`, 목록은 `[n]`"""
    return f"{{{len(value)}}}" if isinstance(value, dict) else f"[{len(value)}]"


def _cell(value: Any) -> str:
    """한 줄 요약의 원소 하나 - dict 와 목록은 원소 수"""
    return _count(value) if isinstance(value, (dict, list)) else str(value)


def _line(values: list) -> str:
    """목록의 한 줄 요약 - 넷을 넘으면 처음 셋, 줄임표, 마지막 하나"""
    _parts = [_cell(_v) for _v in values]
    if len(_parts) > 4:
        _parts = _parts[:3] + ["..."] + _parts[-1:]
    return f"[{', '.join(_parts)}]"


def _records(value: list) -> bool:
    """원소가 모두 dict 인 목록인지 - 빈 목록은 제외"""
    return bool(value) and all(isinstance(_v, dict) for _v in value)


class Tree_View(QTreeWidget):
    """JSON 형식의 문서 하나

    - dict 와 목록은 원소마다 자식 항목 - 목록의 key 는 0 부터의 번호
    - dict 와 목록의 값 열은 원소 수 - dict 는 `{n}`, 목록은 `[n]`
    - 자식 항목은 깊이 `depth` 까지 - 더 깊은 것은 원소 수만
    - 목록 안의 목록은 자식 없이 값 열에 한 줄 요약
    - 원소가 모두 dict 인 목록은 자식 없이 원소 수만

    Attributes:
        double_clicked: 더블클릭한 항목 - `(key 문자열, 값)`
    """

    double_clicked = Signal(str, object)

    def __init__(self, depth: int, parent: QWidget | None = None) -> None:
        """
        Args:
            depth: 표시할 깊이 - 최상위 key 가 1

        Raises:
            TypeError: int 가 아닌 `depth`
            ValueError: 1 보다 작은 `depth`
        """
        if type(depth) is not int:
            raise TypeError(f"depth must be int - got {depth!r}")
        if depth < 1:
            raise ValueError(f"depth must be >= 1 - got {depth}")
        super().__init__(parent)
        self._depth = depth
        self.setHeaderLabels(["key", "값"])
        self.itemDoubleClicked.connect(self._on_double)

    def Set_doc(self, doc: dict) -> None:
        """문서를 교체 - 모든 항목을 펼친 상태로 표시

        Raises:
            TypeError: dict 가 아닌 `doc`
        """
        if not isinstance(doc, dict):
            raise TypeError(f"doc must be dict - got {type(doc).__name__}")
        self.clear()
        for _k, _v in doc.items():
            self._add(self.invisibleRootItem(), _k, _v, 1)
        self.expandAll()

    def _add(self, parent: QTreeWidgetItem, key: Any, value: Any, level: int,
             in_list: bool = False) -> None:
        """항목 하나와 그 자식을 추가

        Args:
            parent: 부모 항목
            key: 문서의 key 또는 목록의 번호
            value: 항목의 값
            level: 항목의 깊이
            in_list: 부모가 목록인지
        """
        _inline = in_list and isinstance(value, list)
        _item = QTreeWidgetItem(parent, [str(key), _line(value) if _inline else self._text(value)])
        _item.setData(0, _VALUE, value)
        if _inline or level >= self._depth:
            return
        if isinstance(value, dict):
            for _k, _v in value.items():
                self._add(_item, _k, _v, level + 1)
        elif isinstance(value, list) and not _records(value):
            for _at, _v in enumerate(value):
                self._add(_item, _at, _v, level + 1, in_list=True)

    @staticmethod
    def _text(value: Any) -> str:
        """값 열의 문자열 - dict 와 목록은 원소 수, None 은 빈 문자열"""
        if value is None:
            return ""
        if isinstance(value, (dict, list)):
            return _count(value)
        return str(value)

    def _on_double(self, item: QTreeWidgetItem, _column: int) -> None:
        self.double_clicked.emit(item.text(0), item.data(0, _VALUE))
