"""문자열 control 의 흐름 - 입력, 빈 값, 목록, 경로와 대화상자의 시작 폴더

입력 파일 없음 - 경로는 `tmp_path` 에 생성, 대화상자는 mock
"""

from __future__ import annotations

import os
from unittest import mock

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from ui_toolbox.component.control._text import List_Text, Path_Text, Paths_Text, Str_Text


def test_text_flow(tmp_path):
    # step : 신호 - 입력을 마쳤고 내용이 바뀌었을 때만
    _s = Str_Text("a")
    _got: list = []
    _s.value_changed.connect(_got.append)
    QTest.keyClicks(_s, "bc")
    assert _got == [], "Str_Text: silent while typing"
    QTest.keyClick(_s, Qt.Key.Key_Return)
    QTest.keyClick(_s, Qt.Key.Key_Return)
    assert _got == ["abc"], f"Str_Text: once on finish, not when unchanged - {_got}"

    # step : 빈 입력란 - None
    _s.selectAll()
    QTest.keyClick(_s, Qt.Key.Key_Delete)
    QTest.keyClick(_s, Qt.Key.Key_Return)
    assert _s.Value() is None and _got[-1] is None, "Str_Text: empty -> None"
    _s.Set_value(None)
    assert _s.text() == "", "Str_Text: None -> empty field"

    # step : 목록 - 구분자로 나누고 빈 항목은 제외
    _l = List_Text(None, separator=";")
    assert _l.Value() is None, "List_Text: empty -> None"
    _l.setText("a; ;b;")
    assert _l.Value() == ["a", "b"], "List_Text: drops empty pieces"
    _l.Set_value(["x", "y"])
    assert _l.text() == "x; y", "List_Text: joined by separator"

    # step : 실패 - 모르는 `mode`
    with pytest.raises(ValueError):
        Path_Text(mode="save")

    # step : 경로 - 시작 폴더는 기본값의 폴더
    _dir = tmp_path / "d"
    _dir.mkdir()
    _file = _dir / "a.yaml"
    _file.write_text("")
    _p = Path_Text(str(_file), mode="file")
    assert _p._start == str(_dir), "start dir: folder of a default file"

    # step : 경로 - 고르면 시작 폴더도 변경
    with mock.patch.object(QFileDialog, "getOpenFileName", return_value=("/etc/hosts", "")) as _dlg:
        _p._browse()
    assert _dlg.call_args.args[2] == str(_dir), "start dir: dialog opens at the last folder"
    assert _p._start == "/etc", "start dir: folder of the picked path"

    # step : 경로 - 내용이 같으면 신호 없음
    _got: list = []
    _p.value_changed.connect(_got.append)
    _p._commit()
    assert _got == [], "path: silent when text unchanged"

    # step : 폴더 - 비면 None, 시작 폴더는 그 폴더
    _d = Path_Text(None, mode="dir")
    assert _d.Value() is None, "dir: empty -> None"
    _d.Set_value(str(_dir))
    assert _d._start == str(_dir), "start dir: a directory itself"

    # step : 파일 목록 - `os.pathsep` 으로 연결, 시작 폴더는 첫 경로의 폴더
    _ps = Paths_Text([str(_file), "/x/b.png"])
    assert _ps.Value() == [str(_file), "/x/b.png"] and os.pathsep in _ps._edit.text(), "files: joined"
    assert _ps._start == str(_dir), "files: folder of the first path"
    _ps.Set_value(None)
    assert _ps.Value() is None, "files: None"
