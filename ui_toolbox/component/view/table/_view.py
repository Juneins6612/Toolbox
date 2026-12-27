"""table 보기 `Table_View` - 같은 열을 가지는 행의 목록을 표시

행 번호는 모두 원본 행 번호 - 받은 목록에서의 번호, 정렬과 필터와 무관
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QItemSelection, QItemSelectionModel, QModelIndex, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QMenu,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from ._column import Check_names
from ._export import EXPORT, Export, Pick_columns, Write_csv
from ._header import Fit_columns, Is_content, Shown_columns, Size_columns
from ._model import Table_Model


class Table_View(QWidget):
    """표 하나 - 필터, 정렬, 편집, CSV 내보내기

    - 여러 행 선택 가능 - 선택한 행은 `Selection`, 현재 행 하나는 `Current`
    - 선택한 행이 필터로 숨겨지면 선택은 해제, 현재 행은 이웃 행으로 이동
    - 열의 폭은 표의 폭에 맞춰 다시 계산 - 숨긴 열은 제외

    Attributes:
        selected: 선택이 바뀐 뒤의 `Current()` - 선택을 해제해도 `-1` 이 아닐 수 있음,
            선택이 있는지는 `Selection()` 으로 확인
        double_clicked: 더블클릭한 칸 - `(행 번호, 열 이름)`, 편집 가능한 열도 포함
        edited: 사용자가 편집한 값 - `(행 번호, 열 이름, 새 값)`
        menu: 우클릭 메뉴 - 밖에서 항목을 추가하거나 제거, 비면 표시하지 않음
        export_action: `menu` 의 CSV 내보내기 항목
    """

    selected       = Signal(int)
    double_clicked = Signal(int, str)
    edited         = Signal(int, str, object)

    def __init__(self, columns: list[dict], filterable: bool = True, fit_rows: int = 1000,
                 parent: QWidget | None = None) -> None:
        """
        Args:
            columns: 열 선언 - 형식은 `_column`
            filterable: 필터 입력란이 있는지
            fit_rows: 폭을 내용에 맞출 때 확인할 행 수 - 표시된 순서로 앞에서부터,
                `0` 은 화면 안의 행만, `-1` 은 표시된 모든 행

        Raises:
            TypeError: int 가 아닌 `fit_rows`, 잘못된 열 선언
            ValueError: `-1` 보다 작은 `fit_rows`, 잘못된 열 선언
        """
        if type(fit_rows) is not int:
            raise TypeError(f"fit_rows must be int - got {fit_rows!r}")
        if fit_rows < -1:
            raise ValueError(f"fit_rows must be -1 or more - got {fit_rows}")
        super().__init__(parent)
        self._model = Table_Model(columns, self)

        self._view = QTreeView()
        self._view.setModel(self._model)
        self._view.setRootIsDecorated(False)            # 계층이 없어 펼침 표시 제거
        self._view.setUniformRowHeights(True)           # 행이 많을 때의 속도 - 높이를 한 번만 계산
        self._view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        _header = self._view.header()
        _header.setSectionsClickable(True)              # Qt 의 정렬 대신 model 의 `Cycle`
        _header.sectionClicked.connect(self._on_header)
        _header.setStretchLastSection(False)            # 마지막 열의 폭도 `Fit_columns` 로
        _header.setResizeContentsPrecision(fit_rows)
        self._refit = QTimer(self)
        self._refit.setSingleShot(True)
        self._refit.timeout.connect(lambda: Fit_columns(self._view))
        _header.sectionResized.connect(self._on_section_resized)
        self._view.viewport().installEventFilter(self)
        Size_columns(self._view, self._model.Columns())
        Fit_columns(self._view)

        self.menu = QMenu(self)
        self.export_action = self.menu.addAction(EXPORT)
        self.export_action.triggered.connect(self._on_export)
        self.menu.aboutToShow.connect(self._sync_export)

        _lay = QVBoxLayout(self)
        _lay.setContentsMargins(0, 0, 0, 0)
        self._filter: QLineEdit | None = None
        if filterable:
            _lay.addLayout(self._build_filter())
        _lay.addWidget(self._view, stretch=1)

        self._view.selectionModel().selectionChanged.connect(self._on_selection)
        self._view.doubleClicked.connect(self._on_double)
        self._model.edited.connect(self.edited.emit)

    def _build_filter(self) -> QHBoxLayout:
        """필터 입력란과 초기화 버튼을 생성"""
        self._filter = QLineEdit()
        self._filter.setPlaceholderText("필터링 (* 여러 자, ? 한 자)")
        self._filter.setClearButtonEnabled(True)
        self._filter.textChanged.connect(self._model.Filter)
        _reset = QPushButton("초기화")
        _reset.setToolTip("필터링과 정렬을 풀어 원본 순서로")
        _reset.clicked.connect(self.Reset)
        _row = QHBoxLayout()
        _row.setContentsMargins(0, 0, 0, 0)
        _row.addWidget(self._filter, stretch=1)
        _row.addWidget(_reset)
        return _row

    # ── 데이터 ────────────────────────────────────────────────────────────────
    def Set_rows(self, rows: list[dict]) -> None:
        """모든 행을 교체하고 선택을 해제 - 신호 없음

        Raises:
            TypeError, ValueError: 열의 `type` 과 맞지 않는 값 - 기존 행은 그대로
        """
        self._model.Set_rows(rows)

    def Update_rows(self, changes: dict[int, dict]) -> None:
        """일부 행을 교체 - 하나라도 잘못되면 모두 그대로

        선택한 행이 필터로 숨겨질 때만 `selected` 발생

        Args:
            changes: 행 번호 -> 새 행

        Raises:
            IndexError: 없는 행 번호
            TypeError, ValueError: 열의 `type` 과 맞지 않는 값
        """
        self._model.Update_rows(changes)

    def Extend(self, rows: list[dict]) -> None:
        """원본의 끝에 행을 추가 - 선택은 유지, 신호 없음

        Raises:
            TypeError, ValueError: 열의 `type` 과 맞지 않는 값 - 기존 행은 그대로
        """
        self._model.Extend(rows)

    def Rows(self) -> list[dict]:
        """모든 행의 사본 - 원본 순서"""
        return self._model.Rows()

    def Reset(self) -> None:
        """필터와 정렬을 해제"""
        if self._filter is not None:
            self._filter.clear()                    # `textChanged` 로 model 의 필터도 해제
        self._model.sort(-1)

    # ── 선택 ──────────────────────────────────────────────────────────────────
    def Current(self) -> int:
        """현재 행의 번호 - 없으면 `-1`, 선택되지 않은 행일 수 있음"""
        _index = self._view.currentIndex()
        return self._model.Source(_index.row()) if _index.isValid() else -1

    def Selection(self) -> list[int]:
        """선택한 행의 번호 - 표시된 순서"""
        _shown = sorted({_i.row() for _i in self._view.selectionModel().selectedRows()})
        return [self._model.Source(_r) for _r in _shown]

    def Shown_rows(self) -> list[int]:
        """필터를 통과한 모든 행의 번호 - 표시된 순서"""
        return [self._model.Source(_r) for _r in range(self._model.rowCount())]

    def Select(self, at: int) -> None:
        """행 하나만 선택 - `Select_rows([at])`"""
        self.Select_rows([at])

    def Select_rows(self, ats: list[int], notify: bool = True) -> None:
        """선택을 교체 - 현재 행은 `ats` 의 첫 행, 선택할 행이 없으면 그대로

        Args:
            ats: 선택할 행 번호 - 표시되지 않은 행은 무시
            notify: `selected` 를 발생시키는지
        """
        _rows = [_r for _r in (self._model.Shown(_at) for _at in ats) if _r >= 0]
        _last = self._model.columnCount() - 1
        _pick = QItemSelection()
        for _r in _rows:
            _pick.select(self._model.index(_r, 0), self._model.index(_r, _last))
        _was = self.blockSignals(not notify)
        _model = self._view.selectionModel()
        if _rows:
            _model.setCurrentIndex(self._model.index(_rows[0], 0), QItemSelectionModel.SelectionFlag.NoUpdate)
        _model.select(_pick, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.blockSignals(_was)

    # ── 사용자의 조작 ─────────────────────────────────────────────────────────
    def _on_header(self, section: int) -> None:
        """클릭한 열로 정렬 - Shift 를 누르면 다른 열의 정렬도 유지"""
        _shift = QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier
        self._model.Cycle(section, keep=bool(_shift))

    def _on_selection(self, *_args) -> None:
        self.selected.emit(self.Current())

    def _on_double(self, index: QModelIndex) -> None:
        _col = self._model.Columns()[index.column()]
        self.double_clicked.emit(self._model.Source(index.row()), _col["name"])

    # ── 열 숨기기, 폭 ─────────────────────────────────────────────────────────
    def Set_hidden(self, names: set[str]) -> None:
        """`names` 의 열만 숨기고 나머지는 표시

        Raises:
            KeyError: 없는 열 이름
            ValueError: 모든 열을 숨기는 `names`
        """
        _titles = self._model.Titles()
        Check_names(_titles, names)
        if set(_titles) <= set(names):
            raise ValueError("cannot hide every column")
        for _c, _t in enumerate(_titles):
            self._view.setColumnHidden(_c, _t in names)
        Fit_columns(self._view)

    def _on_section_resized(self, column: int, _old: int, _new: int) -> None:
        """내용에 맞추는 열의 폭이 바뀌면 나머지 열의 폭을 다시 계산

        나머지 열의 변경은 무시 - `Fit_columns` 가 이 slot 을 다시 호출하기 때문
        """
        if Is_content(self._view, column):
            self._refit.start()   # Qt 의 폭 계산이 끝난 뒤에 실행 - 도중에 정한 폭은 덮임

    def eventFilter(self, watched, event) -> bool:
        if watched is self._view.viewport() and event.type() == QEvent.Type.Resize:
            Fit_columns(self._view)
        return super().eventFilter(watched, event)

    # ── 메뉴, CSV ─────────────────────────────────────────────────────────────
    def contextMenuEvent(self, event) -> None:
        """표 위의 우클릭에만 `menu` 를 표시 - 필터 입력란은 제외"""
        if not self._view.geometry().contains(event.pos()) or not self.menu.actions():
            return
        self.menu.exec(event.globalPos())

    def _export_rows(self) -> tuple[list[int], bool]:
        """내보낼 행 번호와 그것이 선택한 행인지 - 선택이 없으면 `Shown_rows()`"""
        _chosen = self.Selection()
        return (_chosen, True) if _chosen else (self.Shown_rows(), False)

    def _sync_export(self) -> None:
        """내보내기 항목의 문자열과 활성화를 현재 행 수에 맞춤"""
        _at, _chosen = self._export_rows()
        self.export_action.setText(f"{EXPORT} - {'선택한' if _chosen else '보이는'} {len(_at)} 행")
        self.export_action.setEnabled(bool(_at))

    def Write_csv(self, path: str | Path, at: list[int] | None = None, columns: list[str] | None = None) -> int:
        """CSV 파일로 저장 - 대화상자 없음

        Args:
            at: 저장할 행 번호 - 없으면 `Shown_rows()`
            columns: 저장할 열 이름 - 없으면 표시된 열, 저장은 표의 순서

        Returns:
            저장한 행 수

        Raises:
            KeyError: 없는 열 이름
            OSError: 파일 쓰기 실패
        """
        _keep = Pick_columns(self._model, columns, Shown_columns(self._view))
        return Write_csv(self._model, path, self.Shown_rows() if at is None else at, _keep)

    def _on_export(self) -> None:
        """대화상자로 내보내기 - 행은 `_export_rows`, 후보 열은 표시된 열"""
        Export(self, self._model, self._export_rows()[0], Shown_columns(self._view))
