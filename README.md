# Python EXTENTION utils in AIS

Python에서 자주 사용되는 기능을 별도로 정리하여 이후 모듈로 설치하기 용이하도록 구성한 레포지토리

## Update plan

### system.py

### project.py

- [ ] Config 구조 확장
  - [ ] (신규) Config의 값을 바탕으로 argparse 자동 생성
  - [ ] (개선) ClassVar를 이용한 직렬화, 인자 생성 과정 필터링 개선
  - [ ] (신규) config 값 출력을 통한 검증 구조 제시

- [ ] Registry 구조 확장
  - [x] 함수 등록 기능 추가  

### file.py

### data

- [별도 페이지 참조](./python_toolbox/data/README.md)

## Install

- pip 사용

```bash
# using pip with https
pip install git+https://github.com/SEOULTECH-AIS-gyounghun6612/CORE.git@python_toolbox
```
