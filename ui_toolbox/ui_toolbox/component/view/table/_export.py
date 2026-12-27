"""table 의 CSV 내보내기 - 열 선택 대화상자, 저장 대화상자, 파일 쓰기

인코딩은 `utf-8-sig` - BOM 이 없으면 엑셀에서 한글이 깨짐
"""

from __future__ import annotations

import csv
from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QMessageBox, QVBoxLayout, QWidget

from ._column import Check_names
from ._model import Table_Model

#: 메뉴와 대화상자의 제목
EXPORT = "CSV 내보내기"


class Column_Pick(QDialog):
    """내보낼 열을 고르는 대화상자 - 처음에는 모두 선택

    하나도 고르지 않으면 확인 버튼을 비활성화
    """

    def __init__(self, names: list[str], count: int, parent: QWidget) -> None:
        """
        Args:
            names: 후보 열 이름 - 표의 순서
            count: 내보낼 행 수 - 제목에 표시
        """
        super().__init__(parent)
        self.setWindowTitle(f"{EXPORT} - {count} 행, 칸 선택")
        _lay = QVBoxLayout(self)
        self._boxes = [QCheckBox(_n) for _n in names]
        for _b in self._boxes:
            _b.setChecked(True)
            _b.toggled.connect(self._sync)
            _lay.addWidget(_b)
        _row = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        _row.accepted.connect(self.accept)
        _row.rejected.connect(self.reject)
        _lay.addWidget(_row)
        self._ok = _row.button(QDialogButtonBox.StandardButton.Ok)

    def Names(self) -> list[str]:
        """선택한 열 이름 - 표의 순서"""
        return [_b.text() for _b in self._boxes if _b.isChecked()]

    def _sync(self, *_args) -> None:
        self._ok.setEnabled(bool(self.Names()))


def Pick_columns(model: Table_Model, names: list[str] | None, shown: list[int]) -> list[int]:
    """내보낼 열의 번호 - 표의 순서

    Args:
        names: 내보낼 열 이름 - None 이면 `shown`
        shown: 표시된 열의 번호

    Raises:
        KeyError: 없는 열 이름
    """
    if names is None:
        return shown
    _titles = model.Titles()
    Check_names(_titles, names)
    return [_c for _c, _t in enumerate(_titles) if _t in names]


def Write_csv(model: Table_Model, path: str | Path, at: list[int], columns: list[int]) -> int:
    """행을 CSV 파일로 저장 - 헤더는 열 이름, 값은 표에 표시되는 문자열

    Args:
        at: 저장할 원본 행 번호
        columns: 저장할 열 번호

    Returns:
        저장한 행 수

    Raises:
        OSError: 파일 쓰기 실패
    """
    _titles = model.Titles()
    with open(path, "w", newline="", encoding="utf-8-sig") as _f:
        _out = csv.writer(_f)
        _out.writerow([_titles[_c] for _c in columns])
        for _row in at:
            _line = model.Line(_row)
            _out.writerow([_line[_c] for _c in columns])
    return len(at)


def Export(parent: QWidget, model: Table_Model, at: list[int], shown: list[int]) -> None:
    """대화상자로 열과 경로를 받아 CSV 로 저장 - 실패하면 경고 창

    Args:
        at: 저장할 원본 행 번호 - 저장하는 순서
        shown: 후보 열의 번호
    """
    _titles = model.Titles()
    _pick = Column_Pick([_titles[_c] for _c in shown], len(at), parent)
    if not _pick.exec():
        return
    _path, _ = QFileDialog.getSaveFileName(parent, EXPORT, "table.csv", "CSV (*.csv)")
    if not _path:
        return
    _names = set(_pick.Names())
    try:
        Write_csv(model, _path, at, [_c for _c in shown if _titles[_c] in _names])
    except OSError as _e:
        QMessageBox.warning(parent, EXPORT, f"못 썼습니다.\n\n{_e}")
