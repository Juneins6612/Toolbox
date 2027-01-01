# 앱

```yaml
# app.yaml
size: [1280, 860]
tokens: {accent: "#e07a30"}
project:
  demo: /data/demo
  test: /data/test
```

```python
import sys
from dataclasses import field
from pathlib import Path

from python_toolbox.runtime.meta.meta import Meta
from ui_toolbox.app import App_Config, Open_app


class My_Config(App_Config):
    """창의 크기와 색에 프로젝트 목록을 더한 설정"""

    project: dict[str, str] = field(default_factory=dict)


def Load_config(file: Path) -> My_Config:
    _meta = Meta(My_Config().To_dict())
    _meta.Load(file)
    return My_Config(**_meta.Get())


if __name__ == "__main__":
    config = Load_config(Path("app.yaml"))
    sys.exit(Open_app(
        lambda tokens: My_Page(config, tokens), config     # My_Page -> page 구현
    ))
```

- page 는 함수로 넘김 - Qt 앱이 만들어진 뒤에 생성해야 함
- 색과 여백은 받은 `tokens` 를 page 가 `Fill` 에 넘겨 적용
