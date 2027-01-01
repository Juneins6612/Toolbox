"""영상 편집기의 흐름 - 생성, 보기, 도구마다의 조작, 편집 금지, 확대, 표시 범위

입력 파일 없음 - 영상은 `(100, 200, 3)` 의 빈 배열, 창은 400 x 300 이라 배율은 약 2
"""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtWidgets import QApplication, QVBoxLayout
from PySide6.QtTest import QTest

from ui_toolbox.component.editor.raster._editor import Raster_Editor


def _drag(vp, start: QPoint, end: QPoint, steps: int = 4, modifier=Qt.KeyboardModifier.NoModifier) -> None:
    """왼쪽 버튼으로 `steps` 번에 나눠 드래그"""
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, modifier, start)
    for _i in range(1, steps + 1):
        QTest.mouseMove(vp, start + (end - start) * _i / steps)
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, modifier, end)


def _hover(vp, at: QPointF) -> None:
    """버튼을 누르지 않은 포인터 이동"""
    _none = Qt.MouseButton.NoButton
    QApplication.sendEvent(vp, QMouseEvent(
        QEvent.Type.MouseMove, at, vp.mapToGlobal(at), _none, _none, Qt.KeyboardModifier.NoModifier))


def _wheel(vp, at: QPointF, turn: QPoint) -> None:
    """`at` 에서 휠을 `turn` 만큼 굴림 - `(가로, 세로)`"""
    QApplication.sendEvent(vp, QWheelEvent(
        at, vp.mapToGlobal(at), QPoint(), turn, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase, False))


def _pixel(view, at: QPointF) -> tuple[float, float]:
    """화면의 위치에 있는 원본 픽셀의 좌표"""
    _p = view.mapToScene(at.toPoint())
    return _p.x(), _p.y()


def test_raster_editor_flow():
    # step : 생성 - 보기 상태로 시작, 버튼의 순서
    _e = Raster_Editor(["box", "polygon", "brush", "eraser"], brush_radius=8, brush_step=2.0, min_size=5)
    _e.resize(400, 300)
    _e.show()
    _e.activateWindow()
    _e.Set_image(np.zeros((100, 200, 3), np.uint8))
    QApplication.processEvents()
    _vp = _e._view.viewport()
    _vp.setFocus()
    _c = _vp.rect().center()
    _got: list = []
    _e.box.connect(lambda b, k: _got.append((k, b)))
    _e.vertices.connect(lambda v, c, r, k: _got.append((k, v, c, r)))
    _e.picked.connect(lambda p, t, k: _got.append((k, p, t)))
    assert _e.Tool() == "", "build: starts in view"
    assert list(_e._buttons) == ["view", "box", "polygon", "brush", "eraser"], "build: toolbar order"

    # step : 실패 - 모르는 도구, 중복된 도구, 모르는 위치
    for _kw in (dict(tools=["lasso"]), dict(tools=["box", "box"]), dict(toolbar="middle"), dict(options="left")):
        with pytest.raises(ValueError):
            Raster_Editor(**_kw)
    assert list(Raster_Editor()._buttons) == [], "build: no tools, no view button"

    # step : 배치 - 기본은 편집기 안, 왼쪽이면 세로, None 이면 배치하지 않음
    assert _e.toolbar.parent() is _e and _e.options.parent() is _e, "place: placed inside by default"
    _left = Raster_Editor(tools=["box"], toolbar="left", options=None)
    assert isinstance(_left.toolbar.layout(), QVBoxLayout), "place: left toolbar is vertical"
    assert _left.options.parent() is None, "place: None leaves options to the consumer"

    # step : 보기 - 클릭은 선택, Shift 클릭은 토글
    QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, pos=_c)
    QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, _c)
    assert [(_g[0], _g[2]) for _g in _got] == [("pick", False), ("pick", True)], "view: pick, toggle"
    _got.clear()

    # step : 올가미 - 보기 상태의 드래그, 드래그하는 동안 외곽선
    QTest.mousePress(_vp, Qt.MouseButton.LeftButton, pos=_c)
    for _d in (15, 30, 45):
        QTest.mouseMove(_vp, _c + QPoint(_d, _d // 3))
    assert _e._lasso_preview._dark.path().elementCount() > 0, "lasso: outline while dragging"
    QTest.mouseRelease(_vp, Qt.MouseButton.LeftButton, pos=_c + QPoint(45, 15))
    assert _got and _got[-1][0] == "lasso" and _got[-1][2] is True, "lasso: closed vertices"
    assert _e._lasso_preview._dark.path().elementCount() == 0, "lasso: outline cleared on release"
    _got.clear()

    # step : 상자 - `min_size` 보다 작으면 신호 없음
    QTest.keyClick(_vp, Qt.Key.Key_R)
    assert _e.Tool() == "box", "box: shortcut R"
    _drag(_vp, _c, _c + QPoint(4, 4))
    assert _got == [], "box: silent below threshold (5 px)"
    _drag(_vp, _c, _c + QPoint(40, 30))
    assert _got[-1][0] == "box" and _got[-1][1].shape == (2, 2), "box: (2, 2)"
    assert np.all(_got[-1][1][1] > _got[-1][1][0]), "box: min, max corner order"
    _got.clear()

    # step : 다각형 - 우클릭으로 점 제거, `min_size` 보다 작으면 유지, C 와 Enter 로 완성
    QTest.keyClick(_vp, Qt.Key.Key_P)
    _poly = _e._tools["polygon"]
    for _p in (QPoint(0, 0), QPoint(3, 0), QPoint(3, 3), QPoint(60, 60)):
        QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, pos=_c + _p)
    QTest.mouseClick(_vp, Qt.MouseButton.RightButton, pos=_c)
    assert len(_poly._points) == 3, "polygon: right click drops the last point"
    QTest.keyClick(_vp, Qt.Key.Key_C)
    assert _got == [] and len(_poly._points) == 3, "polygon: below threshold keeps points open"
    QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, pos=_c + QPoint(40, 40))
    QTest.keyClick(_vp, Qt.Key.Key_Return)
    assert _got[-1][0] == "polygon" and _got[-1][1].shape == (4, 2) and _got[-1][2] is True, "polygon: Enter closes"
    _got.clear()

    # step : 브러시 - 드래그하는 동안 미리보기, 놓을 때 신호 한 번
    QTest.keyClick(_vp, Qt.Key.Key_B)
    QTest.mousePress(_vp, Qt.MouseButton.LeftButton, pos=_c)
    QTest.mouseMove(_vp, _c + QPoint(20, 0))
    _stroke = _e._tools["brush"]
    assert _stroke._preview._fill._items, "brush: preview while dragging"
    assert _got == [], "brush: silent while dragging"
    QTest.mouseRelease(_vp, Qt.MouseButton.LeftButton, pos=_c + QPoint(20, 0))
    assert _got[-1][0] == "brush" and _got[-1][2] is False and _got[-1][3] == 8.0, "brush: path, open, radius"
    _got.clear()

    # step : 지우개 - 놓을 때 신호 한 번
    QTest.keyClick(_vp, Qt.Key.Key_E)
    _drag(_vp, _c, _c + QPoint(0, 20))
    assert len(_got) == 1 and _got[0][0] == "eraser", "eraser: once on release"
    _got.clear()

    # step : 반경 단축키 - `brush_step` 을 배율로 나눈 값, 최소 1 px
    _spin = _stroke._radius
    for _zoom, _want in ((8.0, 9), (0.25, 16)):
        _e.Set_zoom(_zoom)
        _spin.setValue(8)
        QTest.keyClick(_vp, Qt.Key.Key_BracketRight)
        assert _spin.value() == _want, f"radius: ] at zoom {_zoom} -> {_spin.value()}"
    _e.Reset_zoom()
    QApplication.processEvents()

    # step : 편집 금지 - 도구, 토글, 올가미는 금지, 하나를 고르는 클릭은 가능
    _e.setEnabled(False)
    assert not _e.isEnabled() and not _e.toolbar.isEnabled(), "lock: editing blocked, toolbar off"
    _drag(_vp, _c, _c + QPoint(0, 30))
    assert _got == [], "lock: tools blocked"
    _e.Set_view()
    QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, _c)
    _drag(_vp, _c, _c + QPoint(40, 20))
    assert _got == [], "lock: toggle, lasso blocked"
    QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, pos=_c)
    assert [_g[0] for _g in _got] == ["pick"], "lock: single pick stays"
    _e.setEnabled(True)
    _got.clear()

    # step : 편집 대상 - 대상이 바뀔 때만 진행 중인 조작을 취소
    _e.Set_tool("polygon")
    _e.Aim("img1")
    QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, pos=_c)
    _e.Aim("img1")
    assert len(_poly._points) == 1, "aim: same target keeps"
    _e.Aim("img2")
    assert _poly._points == [] and _e.Tool() == "polygon", "aim: new target clears, tool stays"

    # step : Esc - 진행 중인 조작을 취소, 없으면 보기 상태로
    QTest.mouseClick(_vp, Qt.MouseButton.LeftButton, pos=_c)
    QTest.keyClick(_vp, Qt.Key.Key_Escape)
    assert _poly._points == [] and _e.Tool() == "polygon", "Esc: cancels drawing"
    QTest.keyClick(_vp, Qt.Key.Key_Escape)
    assert _e.Tool() == "", "Esc: back to view"

    # step : 보기 버튼 - 도구 버튼과 함께 눌리지 않음
    QTest.keyClick(_vp, Qt.Key.Key_B)
    _e._buttons["view"].click()
    _checked = [_k for _k, _b in _e._buttons.items() if _b.isChecked()]
    assert _e.Tool() == "" and _checked == ["view"], "view button: only view checked"

    # step : 영상 전체에 맞춤 - 창의 크기가 바뀌어도 유지, 배율을 지정하면 해제
    _view = _e._view
    _fit = _e.Effective_zoom()
    _e.resize(800, 600)
    QApplication.processEvents()
    assert _e.Is_fit() and _e.Effective_zoom() > _fit * 1.5, f"fit: follows the window {_e.Effective_zoom()}"
    _e.resize(400, 300)
    QApplication.processEvents()
    _e.Set_zoom(8.0)
    assert not _e.Is_fit(), "fit: off after a zoom"

    # step : 이동 - 픽셀 하나, 영역. 영역이 화면보다 크거나 맞춘 상태면 배율도 변경
    _mid = QPointF(_vp.rect().center())
    _e.Center_on(120, 40)
    assert _pixel(_view, _mid) == pytest.approx((120, 40), abs=1), "center: the pixel in the middle"
    _e.Focus(60, 40, 4, 4, 0.1)
    assert _pixel(_view, _mid) == pytest.approx((62, 42), abs=1), "focus: the area in the middle"
    assert _e.Effective_zoom() == pytest.approx(8.0), "focus: small area keeps the zoom"
    _e.Focus(0, 0, 150, 80, 0.0)
    assert _e.Effective_zoom() < 8.0, "focus: an area over the view zooms out"
    _e.Reset_zoom()
    _e.Focus(90, 40, 20, 10, 0.1)
    assert not _e.Is_fit() and _e.Effective_zoom() > _fit, "focus: zooms in from fit"

    # step : 휠 - 세로는 커서를 기준으로 확대와 축소, 가로는 그대로
    _e.Set_zoom(4.0)
    _e.Center_on(100, 50)
    _at = _mid + QPointF(-40, 30)
    for _turn, _way in ((QPoint(0, 120), 1), (QPoint(0, -120), -1), (QPoint(120, 0), 0), (QPoint(-120, 0), 0)):
        _zoom, _under = _e.Effective_zoom(), _pixel(_view, _at)
        _wheel(_vp, _at, _turn)
        assert np.sign(round(_e.Effective_zoom() - _zoom, 6)) == _way, f"wheel: {_turn} -> {_e.Effective_zoom()}"
        assert _pixel(_view, _at) == pytest.approx(_under, abs=1), f"wheel: {_turn} keeps the pixel"

    # step : 표시 범위 - 범위에 맞춤, 포인터도 범위 안, 영상은 그대로
    _e.Set_crop((50, 20, 60, 40))
    assert _e.Crop().getRect() == (50, 20, 60, 40) and _e.Is_fit(), "crop: fits the range"
    assert _e.Source_size() == (100, 200) and _e.Effective_zoom() > _fit, "crop: the image stays"
    _seen: list = []
    _e.hovered.connect(_seen.append)
    _hover(_vp, QPointF(1, 1))
    _hover(_vp, QPointF(_vp.width() - 2, _vp.height() - 2))
    assert np.allclose(_seen, [(50, 20), (110, 60)], atol=0.5), f"crop: pointer kept inside {_seen}"

    # step : 영상의 교체 - 표시 범위는 크기가 같으면 유지, 다르면 해제
    _e.Set_image(np.zeros((100, 200), np.uint8))
    assert _e.Crop() is not None, "replace: same size keeps the crop"
    _e.Set_image(np.zeros((40, 50), np.uint8))
    assert _e.Crop() is None and _e.Is_fit(), "replace: another size drops the crop"
    assert _pixel(_view, _mid) == pytest.approx((25, 20), abs=1), "replace: the new image in view"

    # step : 비우기 - 영상과 표시 범위가 없음, 포인터의 신호 없음. 영상보다 먼저 정한 범위는 유지
    _e.Set_crop((5, 5, 10, 10))
    _e.Clear_image()
    assert _e.Image() is None and _e.Source_size() is None and _e.Crop() is None, "clear: nothing left"
    _seen.clear()
    _hover(_vp, _mid)
    assert _seen == [], "clear: silent pointer"
    _e.Set_crop((5, 5, 10, 10))
    _e.Set_image(np.zeros((40, 50), np.uint8))
    assert _e.Crop().getRect() == (5, 5, 10, 10), "crop: given before the image"
    _e.Set_crop(None)
    assert _e.Crop() is None and _e.Is_fit(), "crop: None shows the whole image"
