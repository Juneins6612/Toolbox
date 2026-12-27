"""`Runner` 의 흐름 - 다른 스레드의 실행, 신호, 멈춤, `Run` 의 예외, 잘못된 호출

입력 파일 없음 - job 은 `tests/support/_run_jobs.py`
"""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from python_toolbox.runtime.flow import LOCK_FILE, Run_Failure, Sum_up
from python_toolbox.runtime_status import Result, Runtime_Status
from python_toolbox.system import File_Lock
from support._run_jobs import Ending, Outer, Waiting
from support._wait import Wait

from ui_toolbox.pages.progress._runner import Runner


class _Heard:
    """받은 신호와 그 스레드를 순서대로 기록"""

    def __init__(self, runner: Runner) -> None:
        self.started: list[tuple] = []
        self.ended: list[tuple] = []
        self.finished: list[dict[str, Result]] = []
        self.threads: set[int] = set()
        for _name in ("started", "ended"):
            getattr(runner, _name).connect(lambda *_a, _l=getattr(self, _name): self._Take(_l, _a))
        runner.finished.connect(lambda _r: self._Take(self.finished, _r))

    def _Take(self, to: list, value: object) -> None:
        to.append(value)
        self.threads.add(threading.get_ident())

    def Clear(self) -> None:
        for _list in (self.started, self.ended, self.finished):
            _list.clear()


def test_runner_flow(tmp_path: Path) -> None:
    _r = Runner()
    _heard = _Heard(_r)
    _boom = Result(Runtime_Status.FAILED, "ValueError: boom")

    # step : 같은 프로세스와 여러 프로세스의 실행 - 입력마다 신호, 끝에 전체 결과
    for _workers in (1, 2):
        _heard.Clear()
        _r.Start("demo", Ending(), tmp_path / f"run_{_workers}", {"a": "ok", "b": "boom", "c": "ok"}, _workers)
        assert _r.running and _heard.started == [("demo", 3, _workers)], f"run: started {_heard.started}"
        Wait(lambda: not _r.running)
        assert [_count for _, _, _count in _heard.ended] == [1, 2, 3], f"run: counted {_heard.ended}"
        _results = _heard.finished[0]
        assert len(_heard.finished) == 1 and list(_results) == ["a", "b", "c"], f"run: finished {_heard.finished}"
        assert {_n: _res for _n, _res, _ in _heard.ended} == _results, "run: the same results at each end"
        assert _results["b"] == _boom and _results["a"].status == Runtime_Status.OK, f"run: {_results}"
        assert Sum_up(_results).status is Run_Failure.PARTIAL, "run: summed up as it is"
    assert _heard.threads == {threading.get_ident()}, "run: signals in this thread only"

    # step : 작업 안의 `Run` - 안쪽 입력의 신호는 없음
    _heard.Clear()
    _r.Start("demo", Outer(Ending()), tmp_path / "outer", {"a": {"x": "ok", "y": "ok"}, "b": {"x": "boom"}})
    Wait(lambda: not _r.running)
    assert [_n for _n, _, _ in _heard.ended] == ["a", "b"], f"inner: only the outer {_heard.ended}"

    # step : `Run` 자체의 실패 - 그대로 전달
    _heard.Clear()
    with File_Lock(tmp_path / "held" / "a" / LOCK_FILE):
        _r.Start("demo", Ending(), tmp_path / "held", {"a": "ok", "b": "ok"})
        Wait(lambda: not _r.running)
    assert _heard.finished[0]["a"].status is Run_Failure.LOCKED, f"held: {_heard.finished}"

    # step : 로그 파일 - 작업의 로그를 저장
    _file = tmp_path / "log" / "run.log"
    _r.Start("demo", Ending(), tmp_path / "log", {"a": "ok"}, log=_file)
    Wait(lambda: not _r.running)
    assert " INFO job.ending - working" in _file.read_text(), "log: written"

    # step : 멈춤 - 실행 중인 입력은 끝나고 나머지는 시작하지 않음, 중복 시작은 거절
    for _workers in (1, 2):
        _heard.Clear()
        _root = tmp_path / f"stop_{_workers}"
        _r.Start("demo", Waiting(), _root, {str(_i): {} for _i in range(4)}, _workers)
        with pytest.raises(RuntimeError, match="already running"):
            _r.Start("again", Waiting(), _root, {"x": {}})
        Wait((_root / "0" / "started").is_file)
        _r.Stop()
        Wait(lambda: not _r.running)
        assert Sum_up(_heard.finished[0]).status is Runtime_Status.STOPPED, f"stop: {_workers} {_heard.finished}"
        assert not (_root / "3").exists(), f"stop: {_workers} the rest did not start"
    _r.Stop()

    # step : `Run` 의 예외 - 모든 입력이 이유와 함께 실패로 끝남
    _heard.Clear()
    _r.Start("demo", Ending(), tmp_path / "send", {"a": "ok", "b": threading.Lock()}, workers=2)
    Wait(lambda: not _r.running)
    assert [(_n, _count) for _n, _, _count in _heard.ended] == [("a", 1), ("b", 2)], f"error: {_heard.ended}"
    for _res in _heard.finished[0].values():
        assert _res.status is Runtime_Status.FAILED and "'b': cannot be sent" in _res.reason, f"error: {_res}"
        assert "Traceback" in (_res.trace or ""), "error: trace kept"

    # step : 입력 없음 - 호출한 쪽에 예외, 신호 없음
    _heard.Clear()
    with pytest.raises(ValueError, match="no inputs"):
        _r.Start("demo", Ending(), tmp_path, {})
    assert not _r.running and not _heard.started, "none: not started"
