# All-in-One 도메인 체커 v1.0

도메인 등록 여부를 조회할 수 있는 PyQt5 기반 데스크톱 애플리케이션입니다.

![Python](https://img.shields.io/badge/Python-3.7+-blue.svg)
![PyQt5](https://img.shields.io/badge/PyQt5-5.15+-green.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 주요 기능

### 1. 파일 조회 모드 (Tab 1)
- 도메인 목록이 담긴 텍스트 파일(`.txt`)을 불러와 일괄 조회
- 파일 미리보기 기능 제공
- 형식: 한 줄에 하나의 도메인

### 2. 키워드 조합 모드 (Tab 2)
- 핵심 키워드, 접두사, 접미사를 조합하여 도메인 자동 생성
- 다중 확장자 선택 가능 (`.com`, `.net`, `.org`, `.kr`, `.co.kr`)
- 예: `my` + `shop` + `hub` + `.com` = `myshophub.com`

### 3. 글자 수 완전 탐색 모드 (Tab 3)
- 지정된 글자 수의 모든 가능한 조합을 자동 생성
- 문자 집합 선택: 알파벳(a-z), 숫자(0-9)
- 메모리 최적화: 제너레이터 사용으로 대용량 처리 가능
- 예: 3글자 = `aaa.com` ~ `zzz.com` (17,576개)

### 공통 기능
- **일시정지/재개/중지**: 대량 조회 시 언제든 제어 가능
- **실시간 진행 상황**: 프로그레스 바 및 카운터
- **결과 테이블**: 도메인명, 상태, 길이, 조회 시간 표시
- **색상 구분**: 사용 가능(초록), 사용 중(빨간), 오류(노란)
- **CSV 내보내기**: 전체 결과 또는 사용 가능 도메인만 저장

## 설치 방법

### 1. 저장소 클론
```bash
git clone https://github.com/YawnsDuzin/AvailDomainChecker.git
cd AvailDomainChecker
```

### 2. 의존성 설치
```bash
pip install -r requirements.txt
```

또는 직접 설치:
```bash
pip install PyQt5 python-whois
```

## 실행 방법

```bash
python main.py
```

## 파일 구조

```
AvailDomainChecker/
├── main.py           # 애플리케이션 진입점
├── main_window.py    # 메인 GUI 윈도우 클래스
├── workers.py        # 워커 스레드 및 도메인 생성기
├── requirements.txt  # 필요 라이브러리 목록
├── domains.txt       # 샘플 도메인 목록 파일
└── README.md         # 프로젝트 설명서
```

## 기술 스택

- **Python 3.7+**: 프로그래밍 언어
- **PyQt5**: GUI 프레임워크 (QThread, Signal/Slot 패턴)
- **python-whois**: WHOIS 도메인 조회
- **itertools**: 조합 생성 (메모리 효율적인 제너레이터)

## 주의사항

1. **IP 차단 방지**: 조회 간 0.5~1.5초 랜덤 딜레이가 자동 적용됩니다.
2. **대량 조회 경고**: 4글자 이상 완전 탐색은 수십만 개 이상으로 매우 오래 걸립니다.
3. **WHOIS 제한**: 일부 TLD는 WHOIS 서버가 없거나 제한될 수 있습니다.

## 스크린샷

(추후 추가 예정)

## 라이선스

MIT License

## 기여

버그 리포트, 기능 제안, Pull Request 환영합니다!
