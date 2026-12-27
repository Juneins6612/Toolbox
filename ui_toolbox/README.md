# ui_toolbox

Qt 화면을 만드는 라이브러리 - 화면 부품과, yaml 로 그것을 배치한 page

## 구조

- 세 층 - 화면 부품(`component/`) <- yaml 로 화면을 만듦(`builder/`) <- 완성된 page(`pages/`)
- 화살표는 import - 왼쪽은 오른쪽을 모름. 다른 화살표로 이어지는 import 는 생략
- `component/` 바로 아래 파일은 기본 구조, 폴더는 창 안에 놓는 부품의 범주
- `pages/` 는 `__init__.py` 없음 - page 마다 폴더

```mermaid
graph RL
    style_file["<b>style.py</b><br/>Tokens, Palette, Base, Space"]
    subgraph component [component/]
        adapter["<b>_adapter.py</b><br/>Adapter"]
        main["<b>main.py</b><br/>Main"]
        popup["<b>popup.py</b><br/>Popup"]
        layout["<b>layout/</b><br/>Head, Section, Line"]
        control["<b>control/</b><br/>Bool_Check, Int_Spin, Control_Group ..."]
        view["<b>view/</b><br/>Table_View, Tree_View, Progress_Bar"]
        editor["<b>editor/</b><br/>Raster_Editor"]
        reg["<b>__init__.py</b><br/>COMPONENTS, PAGES"]
    end
    subgraph builder [builder/]
        make["<b>_make.py, _qt.py</b><br/>이름 -> 클래스, 생성"]
        names["<b>names.py</b><br/>Names"]
        menu["<b>_menu.py</b><br/>Action_Config"]
        sheet["<b>_sheet.py</b><br/>style 을 QSS 로"]
        widget["<b>_widget.py</b><br/>2단계 부품 - Widget_Config"]
        window["<b>_window.py</b><br/>1단계 창 - Window_Config, Link_Config"]
        fill["<b>__init__.py</b><br/>Fill"]
    end
    subgraph pages [pages/]
        subgraph progress [progress/]
            runner["<b>_runner.py</b><br/>Runner"]
            progress_popup["<b>__init__.py</b><br/>Progress_Popup"]
        end
    end
    app["<b>app.py</b><br/>App_Config, Open_app"]
    layout --> adapter
    control --> adapter
    reg --> layout
    reg --> control
    reg --> view
    reg --> editor
    reg --> popup
    main --> adapter
    popup --> adapter
    make --> reg
    menu --> make
    menu --> names
    sheet --> make
    widget --> menu
    widget --> sheet
    window --> widget
    fill --> window
    fill --> style_file
    progress_popup --> fill
    progress_popup --> runner
    app --> style_file
```

- 부품은 한 가지 일만, 처리 순서는 page 가 - 부품은 자기 사건(선택, 더블클릭)만 신호로 알림
- yaml 은 배치와 style 까지 - 값과 동작의 연결은 소비처의 Python 코드에서
- 부품은 `component` 에서 import, 창과 `Names` 는 정의한 파일에서 - 재공개만 하는 `__init__.py` 와 `__all__` 없음
- 크기와 색은 style 로 - 배치의 여백과 간격은 토큰, 나머지는 클래스의 생성자 인자
- 창은 root `Main` 하나와 그 아래 `Popup` - 창 객체는 여는 page 하나만 소유
- 여러 page 가 함께 쓰는 것은 창이 아니라 데이터 - 전달은 page 의 Qt Signal, 연결은 공통 부모 page

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `Main`, `Popup` | 부모 클래스 | 소비처의 page |
| `Progress_Popup` | 완성된 page | 소비처의 작업 실행 화면 |
| `App_Config` | 부모 클래스 | 소비처의 앱 설정 |
| `Fill` | 함수 | yaml 로 page 채우기 |
| `COMPONENTS` | 이름 -> 클래스의 dict | yaml 의 `items`, 소비처의 부품 추가 |
| `PAGES` | 이름 -> 클래스의 dict | yaml 의 `link`, 소비처의 popup page 추가 |
| `Adapter` | 부모 클래스 | 자식을 받는 새 부품 |
| `Window_Adapter` | 부모 클래스 | `Main`, `Popup` 이 아닌 새 창 |
| `Editor_Base` | 부모 클래스 | 새 편집기 |
| `Value`, `Set_value`, `value_changed` | 이름 규약 | 값을 가지는 새 부품, `Control_Group` |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 | PySide6, numpy, python_toolbox(`HUB`) |
| `pytest` | `tests/` 흐름 테스트 | `dev` extra |
