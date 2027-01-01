# 개별 작업

1. 단계 하나
2. 여러 단계 - 앞의 결과를 뒤가 씀
3. 하나의 멤버를 공유하는 반복 작업

## 1. 단계 하나

```python
from pathlib import Path

from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.flow import Base_Job


class Scale(Base_Job):
    """원본의 숫자마다 `rate` 배"""

    def __init__(self, rate: float) -> None:          # 모든 입력에 같은 값
        self.rate = rate

    def Work(                                         # 입력마다 다른 값
        self, workspace: Path, key: str, source: Path
    ) -> list[float]:
        _values = [_v * self.rate for _v in Read_from(source).Unwrap()]
        Write_to(workspace / key / "values.json", _values).Unwrap()
        return _values
```

- 결과의 자리는 `workspace / key` - 입력마다 겹치지 않게 job 이 나눔
- 원본은 `workspace` 밖에 있어도 됨 - 경로를 입력으로 받음

## 2. 여러 단계

1 의 `Scale` 은 그대로 두고, 다음 단계와 둘을 잇는 상위 job 을 더함

```python
import logging
from pathlib import Path

from python_toolbox.file import Write_to
from python_toolbox.runtime.flow import Base_Job, Check_stop

LOG = logging.getLogger("job.whole")


class Total(Base_Job):
    """숫자의 합에 `offset` 을 더함"""

    def __init__(self, offset: float) -> None:
        self.offset = offset

    def Work(self, workspace: Path, key: str, values: list[float]) -> float:
        _total = sum(values) + self.offset
        Write_to(workspace / key / "total.json", {"total": _total}).Unwrap()
        return _total


class Whole(Base_Job):
    """`scale` 의 결과를 `total` 에 넘김"""

    def __init__(self, scale: Scale, total: Total) -> None:
        self.scale, self.total = scale, total

    def Work(self, workspace: Path, key: str, source: Path) -> None:
        _folder = workspace / key
        _values = self.scale.Work(_folder, "scale", source)
        LOG.info("%s: %d values", key, len(_values))
        Check_stop()
        self.total.Work(_folder, "total", _values)


job = Whole(Scale(rate=2.0), Total(offset=0.0))
```

```text
<workspace>/a/scale/values.json
<workspace>/a/total/total.json
```

- 차례는 상위만 앎 - 단계를 바꾸거나 더할 때 상위만 고침
- 하위에는 상위의 폴더를 `workspace` 로, 단계의 이름을 `key` 로 넘김
- 세부 진행은 `logging` 으로 남기기만 - 파일과 성공, 실패의 기록은 `Run` 이

## 3. 하나의 멤버를 공유하는 반복 작업

모델처럼 준비가 오래 걸리는 것을 여러 단계, 여러 입력이 함께 씀. 그것도 job 하나로 만듦

```python
from pathlib import Path

from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.flow import Base_Job


class Model(Base_Job):
    def __init__(self, file: Path) -> None:
        self.file = file

    def Setup(self) -> None:
        self.net = Load_net(self.file)                # `__init__` 에는 적지 않음


class Find(Base_Job):
    def __init__(self, model: Model) -> None:
        self.model = model

    def Work(self, workspace: Path, key: str, source: Path) -> None:
        _found = self.model.net(Read_from(source).Unwrap())
        Write_to(workspace / key / "found.json", _found).Unwrap()


model = Model(Path("net.bin"))
job = Both(Find(model), Check(model))                 # 같은 객체를 넘김
```

- `Load_net`, 같은 모양의 `Check`, 2 의 `Whole` 처럼 둘을 묶는 `Both` 는 생략
- 입력이 몇 개든 `Setup` 은 프로세스마다 한 번
