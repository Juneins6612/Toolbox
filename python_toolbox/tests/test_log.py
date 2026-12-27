"""로그의 흐름 - 파일에 기록, 수준, 겹쳐 쓰기, 해제, 모르는 수준

자원 파일 없음
"""
from __future__ import annotations

import logging
from pathlib import Path

import pytest

from python_toolbox.log import Write_log


def _Lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def test_log(tmp_path: Path) -> None:
    _root = logging.getLogger()
    _before = _root.level, list(_root.handlers)
    _file = tmp_path / "sub" / "run.log"

    # step : records of every logger go to one file, from the level up
    with Write_log(_file):
        logging.getLogger("job.first").info("batch %d", 3)
        logging.getLogger("other").debug("hidden by the level")
        logging.getLogger("python_toolbox.file").warning("한글")
    _got = _Lines(_file)
    assert len(_got) == 2, f"write: {_got}"
    assert _got[0].endswith(" INFO job.first - batch 3"), f"write: {_got[0]}"
    assert _got[1].endswith(" WARNING python_toolbox.file - 한글"), f"write: {_got[1]}"

    # step : taken off after - the logger is as it was
    logging.getLogger("job").error("not written")
    assert len(_Lines(_file)) == 2, "off: nothing more"
    assert (_root.level, _root.handlers) == _before, "off: root as before"

    # step : again on the same file - added to the end, lower level
    with Write_log(str(_file), "DEBUG"):
        logging.getLogger("other").debug("shown")
    assert _Lines(_file)[2].endswith(" DEBUG other - shown"), "again: appended"

    # step : one inside another - each keeps its own level
    _outer, _inner = tmp_path / "outer.log", tmp_path / "inner.log"
    with Write_log(_outer, "ERROR"):
        with Write_log(_inner, "INFO"):
            logging.getLogger("job").info("inside")
        logging.getLogger("job").error("after")
    assert [_l.rpartition(" - ")[2] for _l in _Lines(_outer)] == ["after"], "nested: outer"
    assert [_l.rpartition(" - ")[2] for _l in _Lines(_inner)] == ["inside"], "nested: inner"

    # step : an error inside goes out, the file is taken off
    with pytest.raises(RuntimeError, match="boom"):
        with Write_log(_file):
            raise RuntimeError("boom")
    assert (_root.level, _root.handlers) == _before, "error: root as before"

    # step : unknown level - refused before anything is made
    with pytest.raises(ValueError, match="LOUD"):
        with Write_log(tmp_path / "none" / "x.log", "LOUD"):
            pass
    assert not (tmp_path / "none").exists(), "level: nothing made"
