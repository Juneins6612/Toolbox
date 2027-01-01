# 부품

1. 값을 가짐
2. 다른 부품을 담음

## 1. 값을 가짐

```python
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDial, QWidget

from ui_toolbox.component import COMPONENTS


class Angle_Dial(QDial):
    """각도 하나 - 0 ~ 359"""

    value_changed = Signal(object)

    def __init__(self, default: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setRange(0, 359)
        self.setWrapping(True)
        self.Set_value(default)
        self.valueChanged.connect(self.value_changed.emit)

    def Value(self) -> int:
        return self.value()

    def Set_value(self, value: int) -> None:       # 신호 없음
        self.blockSignals(True)
        self.setValue(value)
        self.blockSignals(False)


COMPONENTS["Angle_Dial"] = Angle_Dial
```

```yaml
form:
  object_type: Control_Group
  items:
    angle: {object_type: Angle_Dial, title: 각도, args: {default: 90}}
```

- `Value`, `Set_value`, `value_changed` 셋이 있으면 `Control_Group` 이 값으로 다룸
- 사용자가 바꿀 때만 `value_changed`

## 2. 다른 부품을 담음

```python
from typing import ClassVar

from PySide6.QtWidgets import QGridLayout, QWidget

from ui_toolbox.component import COMPONENTS
from ui_toolbox.component._adapter import Adapter


class _Tile_Adapter(Adapter):
    PLACE = frozenset({"wide"})                    # 자식의 `place` 에 쓸 key

    @classmethod
    def Add(
        cls, holder: QWidget, child: QWidget, title: str, place: dict
    ) -> None:
        holder.Add(child, place.get("wide", False))


class Tile_Box(QWidget):
    """한 줄에 `columns` 개씩 - `wide` 면 한 줄을 모두 차지"""

    ADAPTER: ClassVar[type[Adapter]] = _Tile_Adapter

    def __init__(self, columns: int = 2, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._lay = QGridLayout(self)
        self._columns = columns
        self._row = self._col = 0

    def Add(self, child: QWidget, wide: bool = False) -> None:
        _span = self._columns if wide else 1
        if self._col + _span > self._columns:
            self._row, self._col = self._row + 1, 0
        self._lay.addWidget(child, self._row, self._col, 1, _span)
        self._col += _span


COMPONENTS["Tile_Box"] = Tile_Box
```

```yaml
tiles:
  object_type: Tile_Box
  args: {columns: 2}
  items:
    left: {object_type: Readout, args: {default: 왼쪽}}
    right: {object_type: Readout, args: {default: 오른쪽}}
    below: {object_type: Readout, args: {default: 아래}, place: {wide: true}}
```

- 자식을 만들고 채우는 것은 `Fill` 이 - adapter 는 놓는 방법만
- `PLACE` 에 없는 key 를 yaml 에 쓰면 실패
