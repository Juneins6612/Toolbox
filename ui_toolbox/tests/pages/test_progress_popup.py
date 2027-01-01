"""진행 popup 의 흐름 - 시작, 멈춤, 입력마다의 결과, 전체 상태, 설정의 `link`

입력 `tests/resource/pages/progress.yaml` : main 창 - link `run`(Progress_Popup, 제목, 크기)
job 은 `tests/support/_run_jobs.py`
"""

from __future__ import annotations

from pathlib import Path

from python_toolbox.runtime.meta.meta import Meta
from support._run_jobs import Ending, Waiting
from support._wait import Wait

from ui_toolbox.builder import Fill
from ui_toolbox.component.main import Main
from ui_toolbox.pages.progress import Progress_Popup

_RESOURCE = Path(__file__).parents[1] / "resource" / "pages" / "progress.yaml"


def test_progress_popup_flow(tmp_path):
    _pop = Progress_Popup()
    _view, _row = _pop.items.view.items, _pop.items.buttons.items

    # step : 생성 - 대기 상태, 멈춤 버튼 비활성화
    assert _view.state.text() == "대기" and not _row.stop.isEnabled(), "build: waiting state"

    # step : 시작 - 이름과 프로세스 수를 표시, 멈춤 활성화, 닫기 비활성화
    _root = tmp_path / "stop"
    _pop.runner.Start("demo", Waiting(), _root, {"a": {"key": "a"}, "b": {"key": "b"}})
    assert _pop.isVisible() and _row.stop.isEnabled() and not _row.close.isEnabled(), "start: shown, stop on"
    assert _view.state.text() == "demo - 실행 중, 프로세스 1", f"start: {_view.state.text()}"
    assert (_view.bar.value(), _view.bar.maximum()) == (0, 2), "start: bar from zero"

    # step : 멈춤 버튼 - 한 번 누르면 비활성화, 실행은 스스로 끝남
    Wait((_root / "a" / "started").is_file)
    _row.stop.click()
    assert not _row.stop.isEnabled(), "stop: button off after one click"
    Wait(lambda: not _pop.runner.running)
    assert _view.state.text() == "demo STOPPED - 0 of 2 done", f"stop: {_view.state.text()}"
    assert _row.close.isEnabled(), "stop: close on"

    # step : 다시 실행 - 이전 결과는 지움, 입력마다 한 줄, 끝에 전체 상태
    for _workers in (1, 2):
        _inputs = {"a": "ok", "b": "boom", "c": "ok"}
        _pop.runner.Start("demo", Ending(), tmp_path / f"run_{_workers}", _inputs, _workers)
        Wait(lambda: not _pop.runner.running)
        assert (_view.bar.value(), _view.bar.maximum()) == (3, 3), f"run: bar {_workers}"
        _lines = sorted(_view.log.toPlainText().splitlines())
        assert _lines == ["a OK - a done", "b FAILED - ValueError: boom", "c OK - c done"], f"run: {_lines}"
        assert _view.state.text() == "demo PARTIAL - 2 of 3 done", f"run: whole {_view.state.text()}"
        assert _row.close.isEnabled() and not _row.stop.isEnabled(), "run: close on"
    _pop.close()

    # step : 설정의 `link` - import 할 때 `PAGES` 에 추가됨, `args` 는 생성자로
    _meta = Meta()
    _meta.Load(_RESOURCE)
    _w = Main()
    Fill(_w, _meta.Get())
    _run = _w.link.run
    assert isinstance(_run, Progress_Popup) and _run.windowTitle() == "Run", "link: Progress_Popup with title"
    assert (_run.width(), _run.height()) == (400, 300), "link: args to the constructor"
