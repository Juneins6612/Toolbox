# 실행 프로그램

1. 입력 여럿
2. 설정 파일과 명령줄
3. 도중에 멈춤

## 1. 입력 여럿

```python
import sys
from datetime import datetime
from pathlib import Path

from python_toolbox.runtime.flow import Run, Sum_up


def Main(argv: list[str]) -> int:
    job = Whole(Scale(rate=2.0), Total(offset=0.0))     # Whole -> Job 구현
    inputs = {
        _file.stem: {"key": _file.stem, "source": _file}
        for _file in sorted(Path(argv[0]).glob("*.json"))
    }
    results = Run(
        job, "result", inputs, workers=4,
        log=f"log/{datetime.now():%Y%m%d_%H%M%S}.log"
    )
    for _name, _result in results.items():
        print(_name, _result.status.name, _result.reason)
    return 0 if Sum_up(results).status == 0 else 1


if __name__ == "__main__":                 # `workers` 가 2 이상이면 필수
    sys.exit(Main(sys.argv[1:]))
```

- 로그는 세부 진행, 성공과 실패는 `results`
- `inputs` 의 이름은 표시용 - job 이 쓸 `key` 는 입력에 따로

## 2. 설정 파일과 명령줄

설정을 job 과 같은 모양으로 선언하고, 1 의 `job` 을 만드는 줄만 바꿈

```python
from dataclasses import field

from python_toolbox.runtime.meta.meta import Meta
from python_toolbox.runtime.node.config import Config


class Scale_Config(Config):
    rate: float = 2.0


class Total_Config(Config):
    offset: float = 0.0


class Whole_Config(Config):
    scale: Scale_Config = field(default_factory=Scale_Config)
    total: Total_Config = field(default_factory=Total_Config)


def Load_config(texts: list[str]) -> Whole_Config:
    _meta = Meta(Whole_Config().To_dict())     # 기본값
    _meta.Load("config.yaml")                  # 파일
    _meta.Override(texts)                      # 명령줄 - `scale.rate=3`
    return Whole_Config(**_meta.Get())
```

```python
    config = Load_config(argv[1:])
    job = Whole(
        Scale(**config.scale.Get_arg()), Total(**config.total.Get_arg())
    )
```

```text
python program.py source scale.rate=3
```

- 뒤에 부른 것이 앞을 덮음 - 파일에는 바꿀 값만 적음

## 3. 도중에 멈춤

`Run` 은 끝날 때까지 반환하지 않음 - 1 의 `Run` 을 다른 스레드에서 돌리고 신호를 보냄

```python
from concurrent.futures import ThreadPoolExecutor

from python_toolbox.runtime.flow import Run, Stop_signal
```

```python
    stop = Stop_signal()
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(Run, job, "result", inputs, workers=4, stop=stop)
        input("press Enter to stop\n")
        stop.set()
        results = future.result()
```

- 도는 입력은 job 이 `Check_stop` 을 부르는 곳에서 멈춤, 남은 입력은 시작하지 않음
- 둘 다 결과는 `STOPPED`
- 화면의 버튼으로 멈추는 것은 ui_toolbox 의 `page.md`
