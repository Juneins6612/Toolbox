"""표준 logging 의 기록을 파일로 - 다른 모듈을 모름

기록하는 쪽은 `logging.getLogger(이름)` 만 사용
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

#: 한 줄의 형식
FORMAT = "%(asctime)s %(levelname)s %(name)s - %(message)s"


@contextmanager
def Write_log(file: str | Path, level: str = "INFO") -> Iterator[None]:
    """`with` 동안 모든 logger 의 기록을 파일 끝에 추가

    - 외부 라이브러리의 기록도 포함 - 줄이려면 그 logger 의 수준을 조정
    - 다른 프로세스의 기록은 그 프로세스에서 따로 호출

    Args:
        file: 로그 파일 - 없는 폴더는 생성
        level: 표준 수준 이름 - `DEBUG`, `INFO` 등

    Raises:
        ValueError: 모르는 수준
    """
    _file, _root = Path(file), logging.getLogger()
    # `delay` - 수준이 틀리면 파일을 만들지 않음
    _handler = logging.FileHandler(_file, encoding="utf-8", delay=True)
    _handler.setLevel(level)
    _handler.setFormatter(logging.Formatter(FORMAT))
    _file.parent.mkdir(parents=True, exist_ok=True)
    _before = _root.level
    _root.setLevel(min(_before, _handler.level))
    _root.addHandler(_handler)
    try:
        yield
    finally:
        _root.removeHandler(_handler)
        _root.setLevel(_before)
        _handler.close()
