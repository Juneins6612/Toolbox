# page

1. 기본 - 목록에서 고른 것을 옆에 표시
2. popup - 다른 창에서 값을 입력받음
3. 작업을 돌리는 page

## 1. 기본

배치는 yaml, 값과 신호의 연결은 코드

```yaml
# page.yaml
title: 프로젝트
layout: qt_QVBoxLayout
items:
  body:
    object_type: qt_QSplitter
    items:
      table:
        object_type: Table_View
        args:
          columns:
            - {name: name, type: str}
            - {name: path, type: str, width: 2}
        place: {stretch: 1}
      detail:
        object_type: Section
        args: {title: 경로}
        items:
          text: {object_type: Readout}
```

```python
from pathlib import Path
from typing import Any

from python_toolbox.runtime.meta.meta import Meta
from ui_toolbox.builder import Fill
from ui_toolbox.component import Readout, Table_View
from ui_toolbox.component.main import Main
from ui_toolbox.style import Base, Space


class My_Page(Main):
    def __init__(self, config: My_Config, tokens: dict[str, Any]) -> None:
        super().__init__()
        _meta = Meta()
        _meta.Load(Path(__file__).with_name("page.yaml"))
        Fill(self, _meta.Get(), Base(tokens), Space(tokens))

        _body = self.items.body.items                      # yaml 의 key 로 찾음
        self._table: Table_View = _body.table
        self._text: Readout = _body.detail.items.text
        self._table.selected.connect(self._on_selected)
        self._table.Set_rows([
            {"name": _n, "path": _p} for _n, _p in config.project.items()
        ])

    def _on_selected(self, _at: int) -> None:
        _picked = self._table.Selection()
        self._text.Set_value(
            self._table.Rows()[_picked[0]]["path"] if _picked else None
        )
```

- 창 바로 아래의 `items` 에는 자식을 받는 것만 - 표는 `body` 안에

## 2. popup

popup 도 스스로 채우는 page. 열 때 값을 받고, 확인을 누르면 연 쪽이 읽어 감

```yaml
# edit.yaml
title: 프로젝트 수정
layout: qt_QVBoxLayout
items:
  form:
    object_type: Control_Group
    items:
      name: {object_type: Str_Text, title: 이름}
      path: {object_type: Path_Text, title: 경로}
```

```python
from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QWidget

from python_toolbox.runtime.meta.meta import Meta
from ui_toolbox.builder import Fill
from ui_toolbox.component import PAGES, Control_Group
from ui_toolbox.component.popup import Popup


class Edit_Popup(Popup):
    def __init__(
        self, modal: bool = False, size: list[int] | None = None,
        parent: QWidget | None = None
    ) -> None:
        super().__init__(modal=modal, result=True, size=size, parent=parent)
        _meta = Meta()
        _meta.Load(Path(__file__).with_name("edit.yaml"))
        Fill(self, _meta.Get())
        self._form: Control_Group = self.items.form

    def Open(self, value: dict[str, Any]) -> None:
        self._form.Set_value(value)
        self.open()

    def Value(self) -> dict[str, Any]:
        return self._form.Value()


PAGES["Edit_Popup"] = Edit_Popup
```

여는 page 는 1 의 `page.yaml` 에 `link` 를, `My_Page` 에 연결을 더함

```yaml
link:
  edit: {object_type: Edit_Popup, args: {size: [360, 140]}}
```

```python
        # `__init__` 의 끝
        self._edit: Edit_Popup = self.link.edit
        self._table.double_clicked.connect(self._on_open)
        self._edit.accepted.connect(self._on_accepted)

    def _on_open(self, at: int, _column: str) -> None:
        self._at = at
        self._edit.Open(self._table.Rows()[at])

    def _on_accepted(self) -> None:
        self._table.Update_rows({self._at: self._edit.Value()})
```

- `PAGES` 에 넣은 모듈을 `Fill` 전에 import - yaml 은 이름으로만 찾음
- yaml 의 `args` 는 창의 모양만 - 실행 중의 데이터는 `Open` 으로 넘김
- 창은 여는 page 하나만 가짐 - 여러 page 가 함께 쓰는 것은 창이 아닌 데이터, 전달은 page 의 신호로

## 3. 작업을 돌리는 page

`Scale`, `Scale_Config` 는 python_toolbox 로 구현한 job 과 그 설정

```yaml
# run.yaml
title: 실행
layout: qt_QVBoxLayout
link:
  progress: {object_type: Progress_Popup, args: {size: [560, 420]}}
items:
  config:
    object_type: Control_Group
    items:
      rate: {object_type: Float_Spin, title: 배율, args: {min: 0.1, max: 10, default: 2.0}}
  buttons:
    object_type: qt_QHBoxLayout
    place: {align: left}
    items:
      run: {object_type: qt_QPushButton, args: {text: 실행}}
```

```python
from datetime import datetime
from pathlib import Path
from typing import Any

from python_toolbox.runtime.flow import Sum_up
from python_toolbox.runtime.meta.meta import Meta
from python_toolbox.runtime_status import Result
from ui_toolbox.builder import Fill
from ui_toolbox.component import Control_Group
from ui_toolbox.component.main import Main
from ui_toolbox.pages.progress import Progress_Popup
from ui_toolbox.style import Base, Space


class Run_Page(Main):
    def __init__(
        self, inputs: dict[str, dict[str, Any]], tokens: dict[str, Any]
    ) -> None:
        super().__init__()
        _meta = Meta()
        _meta.Load(Path(__file__).with_name("run.yaml"))
        Fill(self, _meta.Get(), Base(tokens), Space(tokens))

        self._inputs = inputs
        self._form: Control_Group = self.items.config
        self._form.Set_value(Scale_Config().To_dict())     # 설정 -> 화면
        self._progress: Progress_Popup = self.link.progress
        self.items.buttons.items.run.clicked.connect(self._on_run)
        self._progress.runner.finished.connect(self._on_finished)
        self.On_close(self._progress.runner.Stop)          # 창을 닫으면 작업도 멈춤

    def _on_run(self) -> None:
        _config = Scale_Config(**self._form.Value())       # 화면 -> 설정
        self.centralWidget().setEnabled(False)
        self._progress.runner.Start(
            "배율", Scale(**_config.Get_arg()), "result", self._inputs,
            workers=4, log=f"log/{datetime.now():%Y%m%d_%H%M%S}.log"
        )

    def _on_finished(self, results: dict[str, Result]) -> None:
        self.centralWidget().setEnabled(True)
        self.statusBar().showMessage(Sum_up(results).reason)
```

- `Control_Group` 의 key 를 설정의 field 이름과 같게 - 통째로 주고받음
- 진행 창은 `Start` 때 스스로 뜸 - 입력마다의 성공과 실패도 거기에 표시
- 결과 데이터를 보이려면 `_on_finished` 에서 job 이 쓴 파일을 읽음
