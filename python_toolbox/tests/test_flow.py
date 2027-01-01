"""job 실행의 흐름 - 단독 실행, `Run`, 프로세스 분배, 실패, 중단, 로그

자원 파일 없음 - job 은 `tests/support/_jobs.py`
"""
from __future__ import annotations

import logging
import sys
import threading
import time
from dataclasses import field
from pathlib import Path

import pytest

from python_toolbox.file import Read_from
from python_toolbox.runtime.flow import (
    Base_Job,
    Check_stop,
    Job_Failure,
    Job_Stop,
    Run,
    Run_Failure,
    Stop_signal,
    Sum_up,
)
from python_toolbox.runtime.flow.worker import Make_ready
from python_toolbox.runtime.meta.meta import Meta
from python_toolbox.runtime.node.config import Config
from python_toolbox.runtime_status import Result, Runtime_Status
from python_toolbox.system import File_Lock
from tests.support._jobs import (
    LOCK_FILE,
    Broken_setup,
    Custom_Failure,
    Custom_Stop,
    Double,
    Double_State,
    Dying_setup,
    Ending,
    Group,
    Late,
    Model,
    Outer,
    Sharing,
    Using,
    Waiting,
    Whole,
    Whole_State,
)


def _Done(*names: str) -> dict[str, Result]:
    """모두 성공한 `Run` 의 반환값"""
    return {_n: Result(Runtime_Status.OK, f"{_n} done") for _n in names}


class _Double_Config(Config):
    rate: int = 2


class _Whole_Config(Config):
    first: _Double_Config = field(default_factory=_Double_Config)
    second: _Double_Config = field(default_factory=_Double_Config)


def _State(folder: Path) -> Whole_State:
    return Whole_State(**Read_from(folder / "state.yaml").Unwrap())


def test_flow(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch
) -> None:
    caplog.set_level(logging.INFO, "job")

    # step : a job by itself - prepared from the top down, result comes back and is written
    _job = Whole(Double(), Double(rate=10))
    Make_ready(_job)
    _state = _job.Work(tmp_path / "alone", 3)
    assert _state.second.result == 60, "alone: linked result"
    assert _State(tmp_path / "alone") == _state, "alone: written result"
    _file = tmp_path / "alone" / "second" / "state.yaml"
    assert _file.is_file(), "alone: folders follow the jobs"
    _own = Double()
    Make_ready(_own)
    assert Run(_own, tmp_path / "own", {"a": 1}) == _Done("a"), "alone: then a run"
    assert _own.setup_count == 1, "alone: not prepared again by the run"
    Check_stop()
    with pytest.raises(NotImplementedError):
        Base_Job().Work(tmp_path)

    # step : run in this process - the job picks its folder, prepared once, one line per end
    caplog.clear()
    _got = Run(_job, tmp_path / "here", {"a": {"source": 1, "key": "in/a"}, "b": 2})
    assert _got == _Done("a", "b"), f"here: ok {_got}"
    _state = _State(tmp_path / "here" / "in" / "a")
    assert _state.second.result == 20, "here: folder from the key, not from the name"
    _state = _State(tmp_path / "here")
    assert _state.second.result == 40, "here: a plain value is one argument"
    assert _job.first.setup_count == 1, "here: not prepared again"
    _lines = [(_r.levelname, _r.getMessage()) for _r in caplog.records]
    assert _lines == [("INFO", "a OK - a done"), ("INFO", "b OK - b done")], f"here: {_lines}"

    # step : run in processes - a prepared job goes over, prepared once per process
    _inputs = {str(_i): {"source": _i, "key": str(_i)} for _i in range(12)}
    _got = Run(_job, tmp_path / "split", _inputs, workers=3)
    assert list(_got) == list(_inputs), "split: in the given order"
    _states = [_State(tmp_path / "split" / _n) for _n in _inputs]
    assert [_s.second.result for _s in _states] == [_i * 20 for _i in range(12)], "split: results"
    assert 1 <= len({_s.pid for _s in _states}) <= 3, "split: processes"
    assert {_s.setup for _s in _states} == {1}, "split: prepared once"

    # step : one resource for several jobs - prepared once, still one in another process
    for _workers in (1, 2):
        _model = Model()
        _root = tmp_path / f"share_{_workers}"
        _names = [str(_i) for _i in range(4)]
        _got = Run(
            Sharing(Using(_model), Using(_model)), _root,
            {_n: {"key": _n} for _n in _names}, workers=_workers
        )
        assert _got == _Done(*_names), f"share: {_workers} {_got}"
        assert {(_root / _n / "count").read_text() for _n in _names} == {"1"}, "share: once"

    # step : the basic structure - defaults, file and CLI texts make the settings, then the job
    (tmp_path / "config.yaml").write_text("first: {rate: 3}\nsecond: {rate: 5}\n")
    _meta = Meta(_Whole_Config().To_dict())
    _meta.Load(tmp_path / "config.yaml")
    _meta.Override(["second.rate=7"])
    _config = _Whole_Config(**_meta.Get())
    _built = Whole(
        Double(**_config.first.Get_arg()), Double(**_config.second.Get_arg())
    )
    assert Run(_built, tmp_path / "basic", {"a": 1}) == _Done("a"), "basic: ok"
    assert _State(tmp_path / "basic").second.result == 21, "basic: settings reach the jobs"

    # step : a node as the input, the workspace as it is - any name, no folder made
    _taken: list[tuple[Path, int]] = []

    class _Take(Base_Job):
        def Work(self, workspace: Path, state: Double_State) -> None:
            _taken.append((workspace, state.result))

    _names = ("a", "../b", "")
    Run(_Take(), tmp_path / "node", {_n: Double_State(value=1, result=7) for _n in _names})
    assert _taken == [(tmp_path / "node", 7)] * 3, f"node: passed as it is {_taken}"
    assert not (tmp_path / "node").exists(), "node: the folder is up to the job"

    # step : failures and stops of the job - each has its own end, the others go on
    _hows = {"ok": "ok", "custom": "custom", "boom": "boom", "enough": "enough", "last": "ok"}
    for _workers in (1, 2):
        caplog.clear()
        _got = Run(Ending(), tmp_path / f"fail_{_workers}", _hows, workers=_workers)
        assert _got == {
            **_Done("ok", "last"),
            "custom": Result(Custom_Failure.CUSTOM, "custom failure"),
            "boom": Result(Runtime_Status.FAILED, "ValueError: boom"),
            "enough": Result(Custom_Stop.ENOUGH, "limit reached")
        }, f"fail: {_workers} {_got}"
        # 번호가 `LOCKED` 와 같음 - 구분은 타입으로
        assert _got["custom"].status is Custom_Failure.CUSTOM, "fail: the job's own kind"
        assert not isinstance(_got["custom"].status, Run_Failure), "fail: not of the run"
        _traced = {_n for _n, _r in _got.items() if _r.trace is not None}
        assert _traced == {"custom", "boom"}, f"fail: trace of the failures only {_traced}"
        _bad = [_r.getMessage() for _r in caplog.records if _r.levelno == logging.ERROR]
        assert len(_bad) == 2, "fail: one error per failure"
        assert all("in Work" in _m for _m in _bad), f"fail: trace in the log {_bad}"
        assert "enough ENOUGH - limit reached" in caplog.messages, "stop: one line"
    _got = Run(Ending(), tmp_path / "arg", {"a": {"zzz": 1}})["a"]
    assert _got.status is Runtime_Status.FAILED, "fail: wrong argument"

    # step : the end does not fit its name - a success is a return, not an exception
    for _error, _status in (
        (Job_Failure, Runtime_Status.OK), (Job_Failure, Custom_Stop.ENOUGH),
        (Job_Stop, Runtime_Status.OK), (Job_Stop, Custom_Failure.CUSTOM)
    ):
        with pytest.raises(ValueError, match="not a (failure|stop)"):
            _error(_status, "x")

    # step : a process that dies - only its input, with what is known of the reason
    _hows = {"ok": "ok", "x": "die", "last": "ok", "y": "die", "end": "ok"}
    _got = Run(Ending(), tmp_path / "die", _hows, workers=2)
    _died = Result(Run_Failure.DIED, "process died (exit code 3)")
    assert _got == {**_Done("ok", "last", "end"), "x": _died, "y": _died}, f"die: {_got}"
    assert isinstance(_got["x"].status, Run_Failure), "die: of the run"
    _got = Run(Dying_setup(), tmp_path / "die_setup", {"a": 1, "b": 2, "c": 3}, workers=2)
    assert list(_got.values()) == [_died] * 3, f"die: while preparing {_got}"
    _got = Run(Ending(), tmp_path / "die_exit", {"a": "exit", "b": "ok"}, workers=2)
    _exit = Result(Run_Failure.DIED, "process died (SystemExit: bad license)")
    assert _got == {"a": _exit, **_Done("b")}, f"die: exit {_got}"
    assert "in Work" in (_got["a"].trace or ""), "die: exit trace"
    if sys.platform != "win32":  # signal 로 종료되는 경우
        _hows = {"crash": "crash", "kill": "kill", "ok": "ok"}
        _got = Run(Ending(), tmp_path / "die_signal", _hows, workers=2)
        assert _got == {
            "crash": Result(Run_Failure.DIED, "process died (SIGSEGV)"),
            "kill": Result(Run_Failure.DIED, "process died (SIGKILL)"), **_Done("ok")
        }, f"die: signal {_got}"
        assert "in Work" in (_got["crash"].trace or ""), "die: crash trace"
        assert _got["kill"].trace is None, "die: nothing left by a kill"

    # step : what cannot go to another process - refused before anything starts
    _inputs = {"a": "ok", "b": threading.Lock(), "c": "ok"}
    with pytest.raises(ValueError, match="'b': cannot be sent"):
        Run(Ending(), tmp_path / "pickle", _inputs, workers=2)
    assert not (tmp_path / "pickle").exists(), "pickle: nothing started"
    with pytest.raises(TypeError, match="pickle"):
        Run(Using(threading.Lock()), tmp_path / "pickle", {"a": {}}, workers=2)

    # step : broken off in this process - the others are ended too
    with monkeypatch.context() as _patch:
        def _Break(*_: object) -> None:
            raise KeyboardInterrupt

        _patch.setattr("python_toolbox.runtime.flow._Report", _Break)
        with pytest.raises(KeyboardInterrupt):
            Run(Waiting(), tmp_path / "break", {"a": {"wrong": 1}, "b": {"key": "b"}}, workers=2)
    with File_Lock(tmp_path / "break" / "b" / LOCK_FILE, wait=False):
        pass
    for _workers in (1, 2):
        _got = Run(Broken_setup(), tmp_path / "setup", {"a": 1, "b": 2}, workers=_workers)
        assert {_r.reason for _r in _got.values()} == {"RuntimeError: no model"}, f"setup: {_got}"

    # step : a preparation that failed half way - done again, not taken as ready
    for _workers in (1, 2):
        _flag = tmp_path / f"flag_{_workers}"
        _late = Late(_flag)
        for _job in (_late, Outer(_late)):
            _got = Run(_job, tmp_path / "late", {"a": {}})
            assert _got["a"].reason == "RuntimeError: no model yet", f"late: {_got}"
        _flag.write_text("model")
        _root = tmp_path / f"late_{_workers}"
        assert Run(_late, _root, {"a": {}}, workers=_workers) == _Done("a"), "late: again"
        assert (_root / "got").read_text() == "model", "late: prepared to the end"

    # step : one member of a group - its failure does not touch the others
    _group = Group(Ending(), Double())
    _got = Run(_group.first, tmp_path / "group", {"a": "boom", "b": "ok"})
    assert _got["a"].status is Runtime_Status.FAILED, f"group: {_got}"
    assert _got["b"] == _Done("b")["b"], f"group: {_got}"
    assert Run(_group.second, tmp_path / "group", {"c": 1}) == _Done("c"), "group: the other"

    # step : told at each end - only the outer inputs, an error there does not stop the others
    _told: list[tuple[str, Result]] = []

    def _On_end(name: str, result: Result) -> None:
        _told.append((name, result))
        raise RuntimeError("no screen")

    for _workers in (1, 2):
        _told.clear()
        caplog.clear()
        _hows = {
            "a": {"key": "a", "x": "boom", "y": "ok"},
            "b": {"key": "b", "x": "ok"}, "c": {"key": "c", "x": "ok"}
        }
        _got = Run(
            Outer(Ending()), tmp_path / f"outer_{_workers}", _hows,
            workers=_workers, on_end=_On_end
        )
        assert _got == _Done("a", "b", "c"), f"told: {_got}"
        assert dict(_told) == _got and len(_told) == 3, f"told: once each {_told}"
        _failed = [_r for _r in caplog.records if "on_end failed" in _r.getMessage()]
        assert len(_failed) == 3 and all(_r.exc_info for _r in _failed), "told: in the log"
        _ends = (tmp_path / f"outer_{_workers}" / "a" / "ends").read_text()
        assert _ends == "-1 0", "told: the inner run goes on after a failure"

    # step : a lock taken by the job and held by another - its own end, the others go on
    with File_Lock(tmp_path / "held" / "a" / LOCK_FILE):
        _got = Run(Waiting(), tmp_path / "held", {"a": {"key": "a"}})["a"]
        assert _got.status is Run_Failure.LOCKED, f"held: locked {_got}"
        assert "Held" in (_got.trace or ""), "held: trace"
    for _workers in (1, 2):
        _got = Run(Ending(), tmp_path / "held", {"a": "held", "b": "ok"}, workers=_workers)
        _held = Result(Run_Failure.LOCKED, "device busy")
        assert _got == {"a": _held, **_Done("b")}, f"held: {_workers} {_got}"

    # step : all together - a failure first, then a stop
    _kinds = {
        "ok": Result(Runtime_Status.OK), "bad": Result(Custom_Failure.CUSTOM),
        "dead": Result(Run_Failure.DIED), "stop": Result(Custom_Stop.ENOUGH)
    }
    for _names, _want in (
        (["ok"], Result(Runtime_Status.OK, "1 of 1 done")),
        (["ok", "stop"], Result(Runtime_Status.STOPPED, "1 of 2 done")),
        (["ok", "bad", "stop"], Result(Run_Failure.PARTIAL, "1 of 3 done")),
        (["bad", "stop"], Result(Run_Failure.PARTIAL, "0 of 2 done")),
        (["bad", "dead"], Result(Runtime_Status.FAILED, "0 of 2 done"))
    ):
        _got = Sum_up({_n: _kinds[_n] for _n in _names})
        assert _got == _want and _got.status is _want.status, f"sum: {_names} {_got}"
    with pytest.raises(ValueError, match="no results"):
        Sum_up({})

    # step : stop - the working one ends, the rest does not start
    for _workers in (1, 2):
        _stop, _root = Stop_signal(), tmp_path / f"stop_{_workers}"
        _ends: dict[str, Result] = {}
        _names = [str(_i) for _i in range(8)]
        _thread = threading.Thread(target=lambda: _ends.update(
            Run(Waiting(), _root, {_n: {"key": _n} for _n in _names}, workers=_workers, stop=_stop)
        ))
        _thread.start()
        _until = time.monotonic() + 8
        while not (_root / "0" / "started").is_file() and time.monotonic() < _until:
            time.sleep(0.05)
        _stop.set()
        _thread.join(8)
        assert not _thread.is_alive(), f"stop: {_workers} still running"
        assert list(_ends) == _names, f"stop: {_workers} {_ends}"
        _stopped = Result(Runtime_Status.STOPPED, "stop requested")
        assert list(_ends.values()) == [_stopped] * 8, f"stop: {_ends}"
        assert not (_root / "7").exists(), "stop: the rest did not start"

    # step : stop reaches the run inside the work
    for _workers in (1, 2):
        _stop, _root = Stop_signal(), tmp_path / f"inner_{_workers}"
        _timer = threading.Timer(1.0, _stop.set)
        _timer.start()
        _began = time.monotonic()
        _inputs = {"a": {_n: {"key": _n} for _n in "xy"}}
        _got = Run(Outer(Waiting(), _workers), _root, _inputs, stop=_stop)
        assert time.monotonic() - _began < 8, "inner: stopped early"
        assert _got["a"].status is Runtime_Status.STOPPED, f"inner: {_got}"
        assert (_root / "ends").read_text() == "1 1", "inner: all stopped"

    # step : log of the run - one file for every process, errors of file reading too
    for _workers in (1, 2):
        _file = tmp_path / f"log_{_workers}" / "run.log"
        _hows = {"a": "read", "b": "boom"}
        Run(Ending(), tmp_path / f"log_{_workers}", _hows, workers=_workers, log=_file)
        _text = _file.read_text()
        assert " INFO job - a OK - a done\n" in _text, f"log: {_workers} {_text}"
        assert " ERROR job - b FAILED - ValueError: boom\n" in _text, f"log: {_workers} {_text}"
        assert 'raise ValueError("boom")' in _text, f"log: {_workers} trace"
        assert " WARNING python_toolbox.file - read " in _text, f"log: {_workers} file error"
        logging.getLogger("job").error("after the run")
        assert _file.read_text() == _text, f"log: {_workers} taken off"
        _file = tmp_path / f"log_{_workers}" / "error.log"
        Run(
            Ending(), tmp_path / f"log_{_workers}", _hows, workers=_workers,
            log=_file, level="ERROR"
        )
        assert "WARNING" not in _file.read_text(), f"log: {_workers} level"
        assert " ERROR job - b FAILED" in _file.read_text(), f"log: {_workers} level"

    # step : wrong call
    with pytest.raises(ValueError, match="workers"):
        Run(Ending(), tmp_path, {"a": "ok"}, workers=0)
    with pytest.raises(ValueError, match="no inputs"):
        Run(Ending(), tmp_path, {})
    with pytest.raises(ValueError, match="LOUD"):
        Run(Ending(), tmp_path / "loud", {"a": "ok"}, log=tmp_path / "x.log", level="LOUD")
    assert not (tmp_path / "loud").exists(), "wrong: nothing started"
