"""프로젝트 설정, 모듈 레지스트리 및 실행 템플릿 관리 모듈

이 모듈은 객체 지향적인 설정 데이터 관리, 타입 안전성을 보장하는 모듈 레지스트리,
그리고 프로젝트 파이프라인의 생명주기를 제어하는 베이스 템플릿을 제공합니다.

Requirement:
    - Python >= 3.8
    - argparse
    - pathlib
    - dataclasses
"""
from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any, TypeVar, Callable, Literal, Generic
from dataclasses import dataclass, fields
import argparse

from python_toolbox.file import Utils as File_Utils

# =============================================================================
# 1. Configuration Module
# =============================================================================

@dataclass
class Base_Config:
    """프로젝트 설정값을 담는 베이스 데이터 클래스

    field 메타데이터를 활용하여 직렬화(Serialization) 및 인자(Argument) 변환을 제어합니다.
    중첩된 Base_Config 객체에 대한 재귀적 처리를 지원합니다.
    """

    def Serialize(self) -> dict[str, Any]:
        """설정 객체를 딕셔너리 형태로 직렬화합니다.

        재귀적 탐색을 통해 중첩된 Base_Config 인스턴스 및 리스트 내부의 객체까지
        완벽하게 딕셔너리로 변환합니다.

        Returns:
            dict[str, Any]: 직렬화된 설정 데이터.
        """
        _res = {}
        # DFS 기반 재귀적 직렬화 처리
        for f in fields(self):
            if not f.metadata.get("serialize", True):
                continue

            _value = getattr(self, f.name)
            _serializer: Callable | None = f.metadata.get("serializer")

            # Custom 직렬화 함수 우선 적용
            if _serializer is not None:
                _k, _v = _serializer(_value)
                _res[_k] = _v
                continue

            if isinstance(_value, Base_Config):
                _res[f.name] = _value.Serialize()
            elif isinstance(_value, list):
                _res[f.name] = [
                    item.Serialize() if isinstance(item, Base_Config) else item 
                    for item in _value
                ]
            else:
                _res[f.name] = _value

        return _res

    def Get_args(self) -> dict[str, Any]:
        """설정 객체로부터 실행 인자(Arguments) 딕셔너리를 추출합니다.

        메타데이터의 'arg' 속성에 따라 언패킹(Unpacking) 또는 콜백 기반의
        동적 인자 생성을 지원합니다.

        Returns:
            dict[str, Any]: 추출 및 변환된 인자 딕셔너리.
        
        Raises:
            TypeError: 'unpacking' 모드에서 대상 필드가 dict 타입이 아닐 경우 발생.
        """
        _args = {}
        for f in fields(self):
            _arg_meta = f.metadata.get("arg", True)
            if not _arg_meta:
                continue

            _value = getattr(self, f.name)

            # 중첩 객체의 인자를 현재 레벨로 평탄화(Flattening)
            if isinstance(_value, Base_Config):
                _args[f.name] = _value.Get_args()
                continue

            if _arg_meta == "unpacking":
                if not isinstance(_value, dict):
                    raise TypeError(f"[ERROR] '{f.name}' 필드는 unpacking을 위해 dict 타입이어야 합니다.")
                _args.update(_value)
            elif callable(_arg_meta):
                _args[f.name] = _arg_meta(_value)
            else:
                _args[f.name] = _value

        return _args

    def Write_to(
        self, name: str, save_dir: str | Path, encoding_type: str = "UTF-8"
    ) -> None:
        """현재 설정 상태를 파일로 저장합니다.

        Args:
            name (str): 저장할 파일명 (예: config.json).
            save_dir (str | Path): 파일이 저장될 디렉토리 경로.
            encoding_type (str, optional): 파일 인코딩 형식. Defaults to "UTF-8".
        """
        File_Utils.Write_to(Path(save_dir) / name, self.Serialize(), encoding_type)


C_Type = TypeVar("C_Type", bound=Base_Config)

def Build_from_args(
    cfg_obj: type[C_Type], args: argparse.Namespace | dict[str, Any]
) -> C_Type:
    """메모리상의 인자 데이터를 바탕으로 설정 객체를 생성(Build)합니다.
    
    모든 Config 객체 생성의 최종 관문(Single Source of Truth) 역할을 수행합니다.
    """
    arg_dict = vars(args) if isinstance(args, argparse.Namespace) else args

    try:
        return cfg_obj(**arg_dict)
    except TypeError as e:
        raise ValueError(
            f"[ERROR] Failed to build config '{cfg_obj.__name__}': {e}"
        ) from e


def Read_from_file(
    cfg_obj: type[C_Type], file_path: Path, encoding_type: str = "UTF-8"
) -> C_Type:
    """파일(JSON/YAML)에서 데이터를 읽어와 파이프라인(Build_from_args)에 넘깁니다.
    
    I/O 및 포맷 검증 역할만 수행하며, 객체 생성 책임은 갖지 않습니다.
    """
    _is_ok, _ = File_Utils.Suffix_check(file_path, [".json", ".yaml"], is_fix=False)
    if not _is_ok:
        raise ValueError(f"[ERROR] Unsupported config file format: {file_path.suffix}")

    is_read_ok, data = File_Utils.Read_from(file_path, enc=encoding_type)

    if not is_read_ok or not isinstance(data, dict):
        raise ValueError(f"[ERROR] Failed to read or parse config file: {file_path}")

    # I/O 처리 완료 후, 객체 생성 로직을 Build_from_args로 전면 위임
    return Build_from_args(cfg_obj, data)


def Field_metadata(
    serialize: bool = True,
    arg_mode: Literal["unpacking"] | bool | Callable[[Any], Any] = True,
    serializer: Callable[[Any], tuple[str, Any]] | None = None,
) -> dict[str, Any]:
    """dataclass 필드에 주입할 메타데이터 딕셔너리를 안전하게 생성합니다.

    Args:
        serialize (bool, optional): 직렬화 포함 여부. Defaults to True.
        arg_mode (Literal["unpacking"] | bool | Callable, optional): 인자 추출 방식. Defaults to True.
        serializer (Callable, optional): 커스텀 직렬화 함수. Defaults to None.

    Returns:
        dict[str, Any]: 구성된 메타데이터.
    """
    _meta: dict[str, Any] = {"serialize": serialize, "arg": arg_mode}
    if serializer is not None:
        _meta["serializer"] = serializer
    return _meta


# =============================================================================
# 2. Registry Module
# =============================================================================

T = TypeVar("T")

class Registry(Generic[T]):
    """타입 안전성을 보장하는 모듈 레지스트리 클래스

    등록되는 모든 클래스가 지정된 base_class의 하위 클래스인지 컴파일/임포트 타임에 검증합니다.

    Attributes:
        name (str): 레지스트리의 이름 (로깅 및 디버깅 용도).
        base_class (type[T]): 등록 허용 기준이 되는 최상위 부모 클래스.
    """

    def __init__(self, name: str, base_class: type[T]):
        self.name = name
        self.base_class = base_class
        self._module_dict: dict[str, type[T]] = {}

    def Get(self, key: str) -> type[T]:
        """등록된 모듈 클래스를 반환합니다.

        Args:
            key (str): 등록된 모듈의 식별자(이름).

        Returns:
            type[T]: 요청된 모듈의 클래스 타임.

        Raises:
            KeyError: 해당 키로 등록된 모듈이 없을 경우.
        """
        if key not in self._module_dict:
            raise KeyError(f"'{key}' is not registered in {self.name}")
        return self._module_dict[key]

    def Register_module(self, name: str | None = None) -> Callable[[type[T]], type[T]]:
        """클래스를 레지스트리에 등록하는 데코레이터 팩토리입니다.

        Args:
            name (str | None, optional): 명시적 등록 이름. 지정하지 않으면 클래스명(소문자) 사용. Defaults to None.

        Returns:
            Callable[[type[T]], type[T]]: 실제 등록을 수행하는 데코레이터 함수.
            
        Raises:
            TypeError: 등록하려는 클래스가 base_class의 하위 클래스가 아닌 경우.
            KeyError: 이미 동일한 이름으로 등록된 모듈이 존재하는 경우.
        """
        def _register(cls: type[T]) -> type[T]:
            # 타입 검증 (Fail-fast)
            if not issubclass(cls, self.base_class):
                raise TypeError(f"'{cls.__name__}' must be a subclass of {self.base_class.__name__}")

            module_name = name if name is not None else cls.__name__.lower()
            if module_name in self._module_dict:
                raise KeyError(f"'{module_name}' is already registered in {self.name}")

            self._module_dict[module_name] = cls
            return cls
        return _register


# =============================================================================
# 3. Project Template Module
# =============================================================================
RESULT_ROOT = "./result"


class Project_Template():
    """프로젝트 실행 파이프라인 관리를 위한 독립적 베이스 템플릿

    Config 구조와의 결합을 제거하고, 고유 워크스페이스 생성 및
    Setup -> Run -> Teardown 생명주기를 강제합니다.
    """

    def __init__(self, project_name: str):
        """
        Args:
            name (str): 프로젝트 고유 식별 이름.
        """
        if not project_name:
            raise ValueError("[ERROR] Project name cannot be empty.")

        self.project_name = project_name

        # 타임스탬프 기반 고유 워크스페이스 할당 (덮어쓰기 방지)
        _run_id = f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        self.workspace = Path(RESULT_ROOT) / project_name / _run_id

        self._is_setup_done = False

    def _Setup(self) -> None:
        """작업 환경 초기화 로직. Run() 이전에 반드시 실행되어야 합니다."""
        self.workspace.mkdir(parents=True, exist_ok=True)
        # 하이퍼파라미터 백업 등 필요한 사전 작업 수행
        self._is_setup_done = True

    def Run(self) -> None:
        """메인 비즈니스 로직. 하위 클래스에서 반드시 오버라이딩 해야 합니다.

        Raises:
            RuntimeError: Setup()이 완료되지 않은 상태에서 호출될 경우.
            NotImplementedError: 하위 클래스에서 구현되지 않은 경우.
        """
        if not self._is_setup_done:
            raise RuntimeError(
                f"[ERROR] '{self.project_name}' Run() invoked before Setup() completed.")
        raise NotImplementedError("Subclasses must implement the 'Run' method.")
