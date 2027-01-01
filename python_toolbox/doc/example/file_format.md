# 새 파일 형식

numpy 배열을 `.npy` 로

```python
from pathlib import Path
from typing import Any

import numpy as np

from python_toolbox.file import (
    FILE_PROCESS,
    File_Failure,
    File_Option,
    File_Process,
    Unstorable,
)


class Npy(File_Process):
    """`.npy` <-> numpy 배열"""

    #: 깨진 파일에서 나는 예외 -> 실패의 종류
    READ_ERRORS = {
        ValueError: File_Failure.PARSE, EOFError: File_Failure.PARSE
    }

    @classmethod
    def Check(cls, value: Any, at: str = "") -> None:     # 읽은 값, 쓸 값 모두
        if not isinstance(value, np.ndarray) or value.dtype.hasobject:
            raise Unstorable(f"{at or 'value'}: expected a plain array")

    @classmethod
    def _Read(cls, file: Path, option: File_Option) -> np.ndarray:
        return np.load(file)

    @classmethod
    def _Write(cls, file: Path, data: np.ndarray, option: File_Option) -> None:
        np.save(file, data)


FILE_PROCESS[".npy"] = Npy
```

```python
from python_toolbox.file import Read_from, Write_to

Write_to("points.npy", np.zeros((3, 2))).Unwrap()
points = Read_from("points.npy").Unwrap()
```

- 더하는 줄은 모듈 최상위에 - 다른 프로세스는 그 모듈을 import 해야 형식을 앎
- `_Write` 가 받는 것은 임시 파일의 경로 - 다 쓴 뒤 이름을 바꾸는 것은 부모가
- `READ_ERRORS`, `WRITE_ERRORS` 에 없는 예외는 실패로 바뀌지 않고 그대로 올라옴
- `Payload_Node` 도 같은 표를 씀 - 파일 이름을 `points.npy` 로 하면 배열을 저장
