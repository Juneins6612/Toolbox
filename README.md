# python_toolbox

데이터 구조 선언, 파일 입출력, 설정, job 실행, 로그를 모은 범용 Python 유틸리티

## 구조

- 세 층 - 공용(최상위 파일) <- 파일 입출력(`file/`) <- 실행 중에 쓰는 구조(`runtime/`)
- 화살표는 import - 왼쪽은 오른쪽을 모름. 다른 화살표로 이어지는 import 는 생략

```mermaid
%%{init: {'flowchart': {'subGraphTitleMargin': {'top': 0, 'bottom': 0}}}}%%
graph RL
    system["<b>system.py</b><br/>File_Lock, Operating_System"]
    log["<b>log.py</b><br/>Write_log"]
    status["<b>runtime_status.py</b><br/>Runtime_Status, Failure, Stop, Result"]
    file["<b>file/</b><br/>Read_from, Write_to, FILE_PROCESS, File_Process, File_Failure"]
    subgraph runtime [runtime/]
        subgraph meta [meta/]
            meta_file["<b>meta.py</b><br/>Meta"]
            convert["<b>convert.py</b><br/>Fit, Plain"]
        end
        subgraph node [node/]
            base["<b>base.py</b><br/>Base_Node"]
            config["<b>config.py</b><br/>Config"]
            data["<b>data.py</b><br/>Payload_Node"]
        end
        subgraph flow [flow/]
            job["<b>job.py</b><br/>Base_Job"]
            error["<b>error.py</b><br/>Run_Failure, Job_Failure, Job_Stop"]
            worker["<b>worker.py</b><br/>Check_stop, Stop_signal"]
            run["<b>__init__.py</b><br/>Run, Sum_up"]
        end
    end
    server["<b>server/</b><br/>Server - 구현 전"]
    worker --> log
    file --> status
    meta_file --> file
    base --> convert
    config --> base
    data --> base
    data --> file
    error --> status
    worker --> job
    worker --> error
    error --> system
    run --> worker
    server --> system
```

- 소비처 둘 이상이 쓰는 기능만 포함
- 공개 이름은 `__all__` 의 목록, 없으면 `_` 로 시작하지 않는 이름
- 최상위 파일은 다른 모듈을 모르는 것만
- `runtime/`, `runtime/meta/`, `runtime/node/` 는 `__init__.py` 없이 모듈 경로로 import
- `flow/` 는 `meta/`, `node/` 와 서로 모름
- 데이터는 세 단계 - 위 단계는 아래 단계만 앎, 파일에는 기초 값만 기록
  - 기초 : `str`, 숫자, `bool`, `None` 과 그것들의 `list`, `dict` - `file/`
  - 객체 : `Path`, 시각처럼 Python 이나 설치한 모듈이 제공하는 객체 - `meta/`
  - 노드 : 앞의 둘을 묶어 선언한 구조 - `node/`
- 값 변환은 `meta/` 가, 어느 타입으로 바꿀지는 선언을 아는 노드가 - `file/` 은 검사만

## 기반

| 무엇 | 종류 | 쓰는 곳 |
| --- | --- | --- |
| `Base_Node` | 부모 클래스 | 저장할 데이터, 작업 중인 state |
| `Config` | 부모 클래스 | 설정 |
| `Payload_Node` | 부모 클래스 | 이미지, mesh, 표 |
| `File_Process` | 부모 클래스 | 새 파일 형식 |
| `Tree_Process` | 부모 클래스 | dict, list 를 그대로 담는 새 형식 |
| `File_Option` | 부모 클래스 | 새 파일 형식의 읽기, 쓰기 설정 |
| `Base_Job` | 부모 클래스 | 실행할 작업 |
| `Failure`, `Stop` | 부모 `IntEnum` | 실패, 중단의 종류 |

## Workflow

| 대상 | 목적 | 추가 의존 |
| --- | --- | --- |
| `pip install -e .` | 패키지 설치 - Python 3.10 이상 | `pyyaml` |
| `pytest` | `tests/` 의 흐름 테스트 | `dev` extra |
