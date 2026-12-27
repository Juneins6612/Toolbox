"""tree 보기의 흐름 - 깊이에 따른 자식 항목, 목록의 요약, 더블클릭

입력 파일 없음 - 문서 `_DOC` 에 중첩된 dict, 값의 목록, 목록의 목록, dict 의 목록, None
"""

from __future__ import annotations

import pytest

from ui_toolbox.component.view.tree._view import Tree_View

_DOC = {"obj_id": 12,
        "classification": {"class_name": "bolt", "deep": {"a": {"b": 1}}},
        "scores": [0.9, 0.7],
        "K": [[1, 2, 3, 4, 5, 6], [7, 8]],
        "detections": [{"x": 1}, {"x": 2}],
        "pose": {"x": 1},
        "none": None}


def _rows(item, pad: str = "") -> list[tuple[str, str]]:
    """`item` 아래의 모든 항목 - `(깊이만큼 들여쓴 key, 값)`"""
    _out = []
    for _i in range(item.childCount()):
        _c = item.child(_i)
        _out.append((pad + _c.text(0), _c.text(1)))
        _out += _rows(_c, pad + "  ")
    return _out


def test_tree_view_flow():
    # step : 자식 항목 - 깊이 2 까지
    _t = Tree_View(depth=2)
    _t.Set_doc(_DOC)
    _r = dict(_rows(_t.invisibleRootItem()))
    assert _r["classification"] == "{2}" and _r["  class_name"] == "bolt", "expand: dict children, count"
    assert _r["  deep"] == "{1}" and "    a" not in _r, "expand: beyond depth only count"
    assert _r["  0"] in ("0.9", "[1, 2, 3, ..., 6]"), "list: index keys"
    assert _r["none"] == "", "None: empty text"

    # step : 목록 안의 목록 - 한 줄 요약, 넷을 넘으면 줄임
    _k = [_v for _key, _v in _rows(_t.invisibleRootItem()) if _key.strip() in ("0", "1")]
    assert "[1, 2, 3, ..., 6]" in _k and "[7, 8]" in _k, f"list in list: {_k}"

    # step : dict 의 목록 - 원소 수만, dict 는 자식 항목으로
    _rows_ = _rows(_t.invisibleRootItem())
    assert _r["detections"] == "[2]", "dict list: count only"
    assert ("pose", "{1}") in _rows_ and ("  x", "1") in _rows_, "dict: expanded within depth"

    # step : 더블클릭 - 항목의 key 문자열과 값
    _got: list = []
    _t.double_clicked.connect(lambda k, v: _got.append((k, v)))
    _root = _t.invisibleRootItem()
    for _i in range(_root.childCount()):
        _t.itemDoubleClicked.emit(_root.child(_i), 0)
    assert _got == list((_k, _v) for _k, _v in _DOC.items()), f"double click: {_got}"

    # step : 실패 - 잘못된 깊이, dict 가 아닌 문서
    for _kw, _err in ((dict(depth=0), ValueError), (dict(depth="2"), TypeError)):
        with pytest.raises(_err):
            Tree_View(**_kw)
    with pytest.raises(TypeError):
        _t.Set_doc([1, 2])
