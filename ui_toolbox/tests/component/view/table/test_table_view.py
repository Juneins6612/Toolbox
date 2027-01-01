"""table 보기의 흐름 - 선택, 편집, 정렬과 필터, 열의 폭과 숨기기, 메뉴, CSV 내보내기, 행의 추가

입력 파일 없음 - CSV 는 `tmp_path` 에 저장, 대화상자는 mock
"""

from __future__ import annotations

from unittest import mock

import pytest
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QApplication, QFileDialog

from ui_toolbox.component.view.table._export import Column_Pick
from ui_toolbox.component.view.table._view import Table_View

def _idle() -> None:
    """대기 중인 Qt 이벤트를 처리 - 열의 폭 계산이 끝나게"""
    for _ in range(5):
        QApplication.processEvents()


_COLS = [{"name": "key", "type": "str", "width": 1},
         {"name": "path", "type": "str", "width": 3},
         {"name": "n", "type": "int", "editable": True}]


def test_table_view_flow(tmp_path):
    # step : 생성
    _v = Table_View(_COLS)
    _v.Set_rows([{"key": "b", "path": "/b.yaml", "n": 2, "doc": {"x": 1}}, {"key": "a", "path": "/a.yaml", "n": 1}])
    assert not _v._view.rootIsDecorated(), "build: no expand decoration"
    _sel: list = []
    _v.selected.connect(_sel.append)

    # step : 선택 - 신호는 원본 행 번호
    _v.Select(1)
    assert _sel == [1], "select: source row"
    assert _v.Current() == 1 and _v.Selection() == [1], "select: current, selection"

    # step : 여러 행의 선택 - `notify` 가 False 면 신호 없음, 현재 행은 첫 행
    _n = len(_sel)
    _v.Select_rows([0, 1], notify=False)
    assert len(_sel) == _n and _v.Selection() == [0, 1] and _v.Current() == 0, "select rows: silent, current first"

    # step : 일부 행의 교체 - 선택은 원본 행을 따라감
    _v.Update_rows({1: {"key": "a", "path": "/a.yaml", "n": 5}})
    assert _v.Selection() == [0, 1] and _v.Rows()[1]["n"] == 5, "update: selection kept"

    # step : 편집 신호 - model 의 신호를 그대로 전달
    _edits: list = []
    _v.edited.connect(lambda at, name, value: _edits.append((at, name, value)))
    _v._model.setData(_v._model.index(_v._model.Shown(1), 2), 1)
    assert _edits == [(1, "n", 1)], "edited: relayed from model"

    # step : 더블클릭 - 원본 행 번호와 열 이름, 모든 열
    _dbl: list = []
    _v.double_clicked.connect(lambda at, name: _dbl.append((at, name)))
    _model = _v._model
    _v._view.doubleClicked.emit(_model.index(_model.Shown(0), 1))
    assert _dbl[-1] == (0, "path"), "double click: source row, column name"
    _v._view.doubleClicked.emit(_model.index(_model.Shown(1), 2))
    assert _dbl[-1] == (1, "n"), "double click: any column"

    # step : 헤더로 정렬, 필터, 초기화
    _v._on_header(2)
    assert [_v.Rows()[_i]["key"] for _i in _v.Shown_rows()] == ["a", "b"], "header: n ascending"
    _v._filter.setText("b.y")
    assert _v.Shown_rows() == [0], "filter bar"
    _v.Reset()
    assert _v.Shown_rows() == [0, 1] and _v._filter.text() == "", "reset: source order"

    # step : 열의 폭 - 선언한 비율, 표의 폭에 맞춤
    _v.resize(600, 300)
    _v.show()
    _widths = [_v._view.columnWidth(_c) for _c in range(3)]
    assert sum(_widths) == _v._view.viewport().width(), f"width: sum fits the view {_widths}"
    assert _widths[1] > _widths[0] * 2, f"width: ratio 1 : 3 kept {_widths}"

    # step : 열 숨기기 - 나머지 열이 표의 폭에 맞춤, 다시 표시하면 비율 복원
    _v.Set_hidden({"path"})
    _shown = [_v._view.columnWidth(_c) for _c in (0, 2)]
    assert _v._view.isColumnHidden(1) and sum(_shown) == _v._view.viewport().width(), f"hide: rest fit {_shown}"
    _v.Set_hidden(set())
    _widths = [_v._view.columnWidth(_c) for _c in range(3)]
    assert sum(_widths) == _v._view.viewport().width() and _widths[1] > _widths[0], f"unhide: fit again {_widths}"
    _v.hide()

    # step : 내용에 맞춘 폭 - 표시된 행의 앞 `fit_rows` 개로 계산, 남은 폭은 나머지 열에
    _rows = [{"n": 1, "memo": "a"}, {"n": 2, "memo": "b"}, {"n": 123456789012, "memo": "c"}]
    _cols = [{"name": "n", "type": "int", "width": "content", "format": ","}, {"name": "memo", "type": "str", "width": 1}]
    _widths = {}
    for _fit in (2, -1):
        _c = Table_View(_cols, fit_rows=_fit)
        _c.Set_rows(_rows)
        _c.resize(600, 300)
        _c.show()
        _idle()
        _widths[_fit] = _c._view.columnWidth(0)
        assert _widths[_fit] + _c._view.columnWidth(1) == _c._view.viewport().width(), f"content: rest to ratio ({_fit})"
        if _fit == -1:
            _c._filter.setText("a")
            _idle()                                     # 나머지 열은 Qt 의 폭 계산 뒤에 맞춤
            assert _c._view.columnWidth(0) < _widths[-1], "content: filtered row not measured"
            assert _c._view.columnWidth(0) + _c._view.columnWidth(1) == _c._view.viewport().width(), \
                "content: refit after filter"
        _c.hide()
    assert _widths[2] < _widths[-1], f"content: fit_rows samples the first rows {_widths}"

    # step : 실패 - `-1` 보다 작거나 int 가 아닌 `fit_rows`
    with pytest.raises(ValueError):
        Table_View(_cols, fit_rows=-2)
    with pytest.raises(TypeError):
        Table_View(_cols, fit_rows=1.5)

    # step : 실패 - 없는 열 숨기기, 모든 열 숨기기
    with pytest.raises(KeyError):
        _v.Set_hidden({"nothing"})
    with pytest.raises(ValueError):
        _v.Set_hidden({"key", "path", "n"})

    # step : CSV - 열 이름, 표시되는 문자열, BOM, 표시된 열 또는 지정한 열
    _path = tmp_path / "t.csv"
    assert _v.Write_csv(_path) == 2, "CSV: row count"
    assert _path.read_text(encoding="utf-8-sig").splitlines() == ["key,path,n", "b,/b.yaml,2", "a,/a.yaml,1"], "CSV: content"
    assert _path.read_bytes().startswith(b"\xef\xbb\xbf"), "CSV: BOM"
    _v.Write_csv(_path, [1], ["n", "key"])
    assert _path.read_text(encoding="utf-8-sig").splitlines() == ["key,n", "a,1"], "CSV: named columns in table order"
    _v.Set_hidden({"path"})
    _v.Write_csv(_path, [1])
    assert _path.read_text(encoding="utf-8-sig").splitlines() == ["key,n", "a,1"], "CSV: shown columns by default"
    _v.Set_hidden(set())

    # step : 메뉴 - 문자열에 행 수를 표시, 소비처가 항목을 제거
    _v.Select(0)
    _v.menu.aboutToShow.emit()
    assert _v.export_action.text().endswith("1 행") and _v.export_action.isEnabled(), "menu: export text follows rows"
    _v.menu.removeAction(_v.export_action)
    assert _v.menu.actions() == [], "menu: consumer removes items"

    # step : 열 선택 대화상자 - 처음에는 모두 선택, 없으면 확인 비활성화, 선택한 열만 저장
    _pick = Column_Pick(["key", "path", "n"], 2, _v)
    assert _pick.Names() == ["key", "path", "n"] and _pick._ok.isEnabled(), "pick: all checked"
    for _b in _pick._boxes:
        _b.setChecked(False)
    assert not _pick._ok.isEnabled(), "pick: ok off without columns"
    _pick._boxes[2].setChecked(True)
    _out = tmp_path / "picked.csv"
    with mock.patch.object(Column_Pick, "exec", return_value=1), \
            mock.patch.object(Column_Pick, "Names", return_value=["n"]), \
            mock.patch.object(QFileDialog, "getSaveFileName", return_value=(str(_out), "")):
        _v._on_export()
    assert _out.read_text(encoding="utf-8-sig").splitlines() == ["n", "2"], "export: chosen column, selected row"

    # step : 실패 - 없는 열의 CSV
    with pytest.raises(KeyError):
        _v.Write_csv(_path, None, ["nothing"])

    # step : 행의 추가 - 원본의 끝, 정렬과 필터의 자리에 표시, 선택은 유지하고 신호 없음
    _v._on_header(0)
    _v.Select(0)
    _sel.clear()
    _v.Extend([{"key": "ab", "path": "/ab.yaml", "n": 3}])
    assert [_r["key"] for _r in _v.Rows()] == ["b", "a", "ab"], "extend: at the end of the source"
    assert _v.Shown_rows() == [1, 2, 0], f"extend: placed by the sort {_v.Shown_rows()}"
    assert _v.Selection() == [0] and _sel == [], "extend: selection kept, silent"
    _v._filter.setText("b.y")
    _sel.clear()
    _v.Extend([{"key": "bb", "path": "/bb.yaml", "n": 4}, {"key": "c", "path": "/c.yaml", "n": 5}])
    assert _v.Shown_rows() == [2, 0, 3], f"extend: placed by the filter {_v.Shown_rows()}"
    assert _v.Selection() == [0] and _sel == [], "extend: selection kept under a filter, silent"

    # step : 실패 - 잘못된 행이 섞인 추가, 기존 행은 그대로
    with pytest.raises((TypeError, ValueError)):
        _v.Extend([{"key": "d", "path": "/d.yaml", "n": 6}, {"key": "e", "path": "/e.yaml", "n": "x"}])
    assert len(_v.Rows()) == 5, "extend: nothing added on a bad row"

    # step : 우클릭 - 표 위에서만 메뉴, 필터 입력란과 빈 메뉴는 제외
    _v.show()
    _idle()
    with mock.patch.object(_v, "menu") as _menu:
        for _on, _items, _times in ((_v._view, ["x"], 1), (_v._filter, ["x"], 1), (_v._view, [], 1)):
            _menu.actions.return_value = _items
            _at = _on.geometry().center()
            _v.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Mouse, _at, _v.mapToGlobal(_at)))
            assert _menu.exec.call_count == _times, f"right click: {type(_on).__name__}, items {_items}"
