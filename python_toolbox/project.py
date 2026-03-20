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
from typing import (
    Any, TypeVar, ClassVar, Callable, Literal, Generic,
    get_origin, get_args, cast
)

import inspect
import collections.abc

from dataclasses import dataclass, fields
import argparse

from python_toolbox.file import Utils as File_Utils

# =============================================================================
# 1. Configuration Module
# =============================================================================

@dataclass
class Base_Config:
    """프로젝트 설정값을 담는 베이스 데이터 클래스

    중첩된 Base_Config 객체에 대한 재귀적 처리를 지원합니다.
    """

    # 행위 기반 이진 규칙 집합
    __exclude_serialize__: ClassVar[set[str]] = set()
    __exclude_args__: ClassVar[set[str]] = set()
    __unpack_args__: ClassVar[set[str]] = set()
    
    # 1:1 매핑 기반 커스텀 제어 딕셔너리
    __custom_keys__: ClassVar[dict[str, str]] = {}
    __custom_serializers__: ClassVar[dict[str, Callable[[Any], Any]]] = {}
    __custom_arg_parsers__: ClassVar[dict[str, Callable[[Any], Any]]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        """MRO 기반 부모 클래스 규칙 누적 병합."""
        super().__init_subclass__(**kwargs)
        
        _merged_ex_ser = set()
        _merged_ex_arg = set()
        _merged_up_arg = set()
        _merged_cus_key = {}
        _merged_cus_ser = {}
        _merged_cus_arg = {}

        # 부모 규칙 누적 (Set 합집합 및 Dict 업데이트)
        for _base in reversed(cls.__mro__):
            _merged_ex_ser |= getattr(_base, "__exclude_serialize__", set())
            _merged_ex_arg |= getattr(_base, "__exclude_args__", set())
            _merged_up_arg |= getattr(_base, "__unpack_args__", set())
            _merged_cus_key.update(getattr(_base, "__custom_keys__", {}))
            _merged_cus_ser.update(getattr(_base, "__custom_serializers__", {}))
            _merged_cus_arg.update(getattr(_base, "__custom_arg_parsers__", {}))
        
        # 병합 완료된 규칙 재할당
        cls.__exclude_serialize__ = _merged_ex_ser
        cls.__exclude_args__ = _merged_ex_arg
        cls.__unpack_args__ = _merged_up_arg
        cls.__custom_keys__ = _merged_cus_key
        cls.__custom_serializers__ = _merged_cus_ser
        cls.__custom_arg_parsers__ = _merged_cus_arg

    def Serialize(self) -> dict[str, Any]:
        """커스텀 콜백 및 예외 규칙이 적용된 재귀적 직렬화 수행.

        Returns:
            dict[str, Any]: 직렬화된 데이터.
        """
        _res = {}
        # 필드 순회
        for f in fields(self):
            # 직렬화 제외 필터링
            if f.name in self.__class__.__exclude_serialize__:
                continue

            _value = getattr(self, f.name)
            # 커스텀 키 매핑
            _key = self.__class__.__custom_keys__.get(f.name, f.name)
            
            # 커스텀 직렬화 함수 확인 및 적용
            _serializer = self.__class__.__custom_serializers__.get(f.name)
            if _serializer is not None:
                _res[_key] = _serializer(_value)
                continue

            # 기본 다차원 재귀적 직렬화 호출
            _res[_key] = self._serialize_value(_value)
            
        return _res

    def _serialize_value(self, value: Any) -> Any:
        """단일 값 또는 컨테이너에 대한 재귀적 직렬화 처리."""
        # Base_Config 처리
        if isinstance(value, Base_Config):
            return value.Serialize()
        # 시퀀스 컬렉션 처리
        if isinstance(value, (list, tuple, set)):
            return type(value)(self._serialize_value(item) for item in value)
        # 딕셔너리 처리
        if isinstance(value, dict):
            return {k: self._serialize_value(v) for k, v in value.items()}
        # 원시 타입 반환
        return value

    def Get_args(self) -> dict[str, Any]:
        """커스텀 콜백 및 규칙 집합 기반 실행 인자 딕셔너리 추출.

        Returns:
            dict[str, Any]: 추출 및 변환된 인자 딕셔너리.
        """
        _args = {}
        # 필드 순회
        for f in fields(self):
            # 인자 제외 필터링
            if f.name in self.__class__.__exclude_args__:
                continue

            _value = getattr(self, f.name)

            # 중첩 설정 객체 완벽 평탄화
            if isinstance(_value, Base_Config):
                _args.update(_value.Get_args())
                continue

            # 커스텀 파싱 함수 적용
            _parser = self.__class__.__custom_arg_parsers__.get(f.name)
            if _parser is not None:
                _args[f.name] = _parser(_value)
                continue

            # 언패킹 처리
            if f.name in self.__class__.__unpack_args__:
                if isinstance(_value, dict):
                    _args.update(_value)
                continue
                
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
        File_Utils.Write_to(
            Path(save_dir) / name, self.Serialize(), encoding_type)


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


# =============================================================================
# 2. Registry Module
# =============================================================================

T = TypeVar("T")
C = TypeVar('C')

class Registry(Generic[T]):
    """타입 및 시그니처 안전성을 보장하는 하이브리드 모듈 레지스트리."""

    def __init__(self, name: str, target_type: Any) -> None:
        self.name = name
        self.target_type = target_type
        self._module_dict: dict[str, T] = {}

        # 1. 타겟 도메인 식별 (클래스 vs Callable)
        self._is_callable_target = (
            get_origin(self.target_type) is collections.abc.Callable)
        self._expected_param_count = -1

        # 2. Callable 시그니처 파라미터 개수 캐싱
        if self._is_callable_target:
            _args = get_args(self.target_type)
            if _args and _args[0] is not ...:
                self._expected_param_count = len(_args[0])
        elif not isinstance(self.target_type, type):
            raise TypeError(f"[ERROR] 지원하지 않는 target_type: {self.target_type}")

    def Get(self, key: str) -> T:
        if key not in self._module_dict:
            raise KeyError(f"'{key}'은(는) {self.name}에 등록되지 않았음.")
        return self._module_dict[key]

    def Register_module(self, name: str | None = None) -> Callable[[C], C]:
        def _register(obj: C) -> C:
            _obj_is_type = inspect.isclass(obj)
            _obj_is_callable = callable(obj)

            _for_callable = self._is_callable_target

            # [핵심 1] XNOR 논리: 클래스 전용에 함수가 오거나, 함수 전용에 클래스가 오면 원천 차단
            if _obj_is_type == _for_callable:
                _target_name = "Callable" if _for_callable else "Class"
                raise TypeError(
                    f"[ERROR] '{getattr(obj, '__name__', obj)}'은(는) "
                    f"레지스트리 목적({_target_name} 전용)과 일치하지 않습니다."
                )

            # [핵심 2] 클래스 상속 계층 검증
            if _obj_is_type:
                if not issubclass(obj, self.target_type):
                    raise TypeError(f"'{obj.__name__}'은(는) '{self.target_type.__name__}'의 하위 클래스여야 함.")
            
            # [핵심 3] Callable 파라미터 개수 런타임 검증 (방어적 프로그래밍)
            elif _obj_is_callable:
                if self._expected_param_count >= 0:
                    sig = inspect.signature(obj)
                    _actual_params = [
                        p for p in sig.parameters.values() 
                        if p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.POSITIONAL_ONLY)
                    ]
                    if len(_actual_params) != self._expected_param_count:
                        raise TypeError(
                            f"[ERROR] 파라미터 개수 불일치. 요구됨: {self._expected_param_count}개, 실제: {len(_actual_params)}개."
                        )
            else:
                raise TypeError(f"[ERROR] '{obj}'은(는) 지원하지 않는 객체 타입입니다.")

            # [핵심 4] 안전한 식별자 추출 및 등록
            _name = name or getattr(
                obj, "__name__", getattr(
                    obj.__class__, "__name__", "")
                ).lower()
            if _name == "<lambda>" or not _name:
                raise ValueError(
                    "이름을 추론할 수 없거나 람다 함수입니다. name 파라미터를 명시하세요.")

            if _name in self._module_dict:
                raise KeyError(f"'{_name}'은(는) 이미 {self.name}에 등록됨.")

            self._module_dict[_name] = cast(T, obj)
            return obj
            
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
