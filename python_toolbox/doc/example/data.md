# 저장할 데이터

1. 정보만
2. 큰 데이터가 딸림

## 1. 정보만

```python
from datetime import date

from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.node.base import Base_Node


class Lens(Base_Node):
    focal_mm: float
    f_number: float | None = None


class Camera(Base_Node):
    name: str
    size: tuple[int, int]
    lens: Lens                                 # 다른 노드를 멤버로
    bought: date | None = None

    def __post_init__(self) -> None:           # 타입 밖의 조건
        if min(self.size) <= 0:
            raise ValueError(f"size {self.size} - must be > 0")


camera = Camera(name="top", size=(640, 480), lens=Lens(focal_mm=8.0))
Write_to("camera.json", camera.To_dict()).Unwrap()
camera = Camera(**Read_from("camera.json").Unwrap())
```

- 읽은 dict 를 그대로 넣으면 선언한 타입으로 돌아옴 - `date`, `tuple`, 멤버 노드까지
- 타입이 다르면 만들 때와 대입할 때 바로 실패

## 2. 큰 데이터가 딸림

1 의 `Camera` 는 그대로 두고, 점 목록을 다른 파일에 저장

```python
from dataclasses import field
from pathlib import Path

from python_toolbox.file import Read_from, Write_to
from python_toolbox.runtime.node.base import Base_Node
from python_toolbox.runtime.node.data import Payload_Node


class Points(Payload_Node):
    unit: str = "mm"


class Scan(Base_Node):
    camera: Camera
    points: Points = field(default_factory=Points)


def Save(scan: Scan, folder: Path) -> None:
    scan.points.Write(folder, "points.json")   # 파일 이름이 정해진 뒤에 정보를 씀
    Write_to(folder / "scan.json", scan.To_dict()).Unwrap()


def Load(folder: Path) -> Scan:
    return Scan(**Read_from(folder / "scan.json").Unwrap())


scan = Scan(camera=camera)
scan.points.data = [[0.1, 0.2], [0.3, 0.4]]
Save(scan, Path("scan"))

scan = Load(Path("scan"))                      # 정보만 읽음
scan.points.Read(Path("scan"))                 # 데이터는 필요할 때
print(scan.points.data)
```

```text
scan/scan.json        camera, points 의 파일 이름과 unit
scan/points.json      점 목록
```

- 정보에는 파일 이름만 남음 - 폴더는 읽고 쓸 때 줌
- `Write` 뒤에는 메모리가 비어 있음 - 다시 쓰려면 `Read`
- 데이터의 형식은 확장자가 정함 - 영상, mesh 는 `file_format.md`
