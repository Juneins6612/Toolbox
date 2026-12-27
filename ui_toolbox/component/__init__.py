"""이름 -> 클래스의 표 둘 - 창 안에 놓는 부품 `COMPONENTS`, popup page `PAGES`

- 바로 아래 파일은 기본 구조 - 창 `Main`, `Popup`, 자식을 받는 부품의 부모 `Adapter`
- 폴더는 창 안에 놓는 부품의 범주 - 배치(`layout/`), 값(`control/`), 보기(`view/`), 편집(`editor/`)
- `COMPONENTS` 는 여기서 부품을 모두 import 해 만듦 - 각 파일이 스스로 등록하지 않음
- 부모 클래스(`Editor_Base`), 도구, 층, model 은 `COMPONENTS` 에 없음
- 소비처의 부품은 `COMPONENTS[이름] = 클래스` 로 추가 - 같은 이름은 교체
- 색은 palette 의 역할로만 지정, 상태는 Qt 속성으로 제공 - 구체적인 값은 style 이 결정
- 부품 안에서 쓰는 다른 부품은 비공개 멤버
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget

from .control._bool import Bool_Check, Bool_Toggle
from .control._choice import Choice_Combo, Choice_Radio, Choices_Check
from .control._group import Control_Group
from .control._number import Float_Slider, Float_Spin, Int_Slider, Int_Spin
from .control._readout import Readout
from .control._text import List_Text, Path_Text, Paths_Text, Str_Text
from .editor.raster._editor import Raster_Editor
from .layout._head import Head
from .layout._line import Line
from .layout._section import Section
from .popup import Popup
from .view._progress import Progress_Bar
from .view.table._view import Table_View
from .view.tree._view import Tree_View

#: 이름 -> popup page 클래스. 그 page 의 모듈이 import 때 추가 - 같은 이름은 교체
PAGES: dict[str, type[Popup]] = {}

#: 이름 -> 부품 클래스 - ui_toolbox 의 것은 이름이 클래스 이름
COMPONENTS: dict[str, type[QWidget]] = {
    _cls.__name__: _cls for _cls in (
        Bool_Check, Bool_Toggle,
        Int_Spin, Float_Spin, Int_Slider, Float_Slider,
        Str_Text, List_Text, Path_Text, Paths_Text,
        Choice_Combo, Choice_Radio, Choices_Check,
        Readout, Control_Group,
        Table_View, Tree_View, Progress_Bar, Raster_Editor,
        Line, Head, Section
    )
}
