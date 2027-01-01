# 그리기 도구

영상 편집기에 선을 긋는 도구를 더함

```python
import numpy as np

from ui_toolbox.component import COMPONENTS, Raster_Editor
from ui_toolbox.component.editor._base import Draw_Tool
from ui_toolbox.component.editor._tool import Tool
from ui_toolbox.component.editor.raster._preview import Preview


class Line_Tool(Draw_Tool):
    """끌어서 선 하나 - 놓으면 `vertices` 발생"""

    TOOLS = (Tool("line", "edit", "╱", "선", "L", "끌어서 선"),)

    def __init__(self, editor: Raster_Editor) -> None:
        super().__init__(editor)
        self._preview = Preview(editor, 900.0)
        self._start: tuple[float, ...] | None = None

    def Press(self, point: tuple[float, ...]) -> None:
        self._start = point

    def Move(self, point: tuple[float, ...]) -> None:      # 누르지 않아도 불림
        if self._start is not None:
            self._preview.Outline([self._start, point], closed=False)

    def Release(self, point: tuple[float, ...]) -> None:
        if self._start is None:                            # Esc 로 취소됨
            return
        _line = np.array([self._start, point], dtype=float)
        self.Clear_transient()
        self._e.vertices.emit(_line, False, 0.0, "line")

    def Clear_transient(self) -> None:
        self._start = None
        self._preview.Clear()

    def Busy(self) -> bool:
        return self._start is not None


class Line_Editor(Raster_Editor):
    TOOL_TYPES = (*Raster_Editor.TOOL_TYPES, Line_Tool)


COMPONENTS["Line_Editor"] = Line_Editor
```

```yaml
canvas:
  object_type: Line_Editor
  args: {tools: [box, line]}
```

받는 page 는 신호의 꼭짓점을 마스크로 바꿔 보관

```python
import numpy as np

from ui_toolbox.component.editor.raster._ops import Rasterize
```

```python
        # `__init__` 에서
        self._mask = np.zeros(image.shape[:2], bool)
        self._canvas.Set_image(image)
        self._canvas.vertices.connect(self._on_vertices)

    def _on_vertices(
        self, points: np.ndarray, closed: bool, radius: float, source: str
    ) -> None:
        if source == "line":
            self._mask |= Rasterize(points, closed, radius, self._mask.shape)
```

- 도구는 그리는 중의 상태만 - 그린 결과와 되돌리기는 받는 page 가 가짐
- 툴바의 버튼, 단축키, Esc 로 취소하는 것은 편집기가
