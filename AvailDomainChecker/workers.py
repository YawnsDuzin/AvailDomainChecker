# -*- coding: utf-8 -*-
"""
도메인 체커 워커 스레드 모듈
===========================
UI 스레드와 분리된 백그라운드 작업을 처리하는 워커 클래스들.
QThread와 Signal/Slot 패턴을 사용하여 GUI 응답성을 유지합니다.

설치 필요 라이브러리:
    pip install PyQt5 python-whois
"""

import time
import random
import socket
import itertools
from typing import Iterator, Optional, Tuple

from PyQt5.QtCore import QThread, pyqtSignal, QMutex, QWaitCondition

# python-whois 라이브러리 임포트
try:
    import whois
    WHOIS_AVAILABLE = True
except ImportError:
    WHOIS_AVAILABLE = False
    print("경고: python-whois 라이브러리가 설치되지 않았습니다.")
    print("설치: pip install python-whois")


class DomainCheckWorker(QThread):
    """
    도메인 조회 워커 스레드 클래스

    도메인 리스트 또는 제너레이터를 받아서 하나씩 WHOIS 조회를 수행합니다.
    일시정지, 재개, 중지 기능을 지원합니다.

    Signals:
        progress_signal: 진행 상황 업데이트 (현재 인덱스, 전체 개수)
        result_signal: 개별 도메인 조회 결과 (도메인명, 상태, 길이)
        finished_signal: 작업 완료 알림
        error_signal: 에러 발생 알림 (에러 메시지)
        status_signal: 상태 메시지 업데이트
    """

    # 시그널 정의
    progress_signal = pyqtSignal(int, int)  # (현재, 전체)
    result_signal = pyqtSignal(str, str, int)  # (도메인, 상태, 길이)
    finished_signal = pyqtSignal()
    error_signal = pyqtSignal(str)
    status_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        """워커 스레드 초기화"""
        super().__init__(parent)

        # 도메인 소스 (리스트 또는 제너레이터)
        self._domains: Optional[Iterator] = None
        self._total_count: int = 0

        # 스레드 제어 플래그
        self._is_running: bool = False
        self._is_paused: bool = False
        self._stop_flag: bool = False

        # 동기화 객체 (일시정지용)
        self._mutex = QMutex()
        self._pause_condition = QWaitCondition()

        # 조회 딜레이 설정 (초)
        self._min_delay: float = 0.5
        self._max_delay: float = 1.5

    def set_domains(self, domains: Iterator, total_count: int) -> None:
        """
        조회할 도메인 설정

        Args:
            domains: 도메인 이터레이터 (리스트 또는 제너레이터)
            total_count: 전체 도메인 개수
        """
        self._domains = domains
        self._total_count = total_count

    def set_delay(self, min_delay: float, max_delay: float) -> None:
        """
        조회 딜레이 설정 (IP 차단 방지)

        Args:
            min_delay: 최소 딜레이 (초)
            max_delay: 최대 딜레이 (초)
        """
        self._min_delay = min_delay
        self._max_delay = max_delay

    def pause(self) -> None:
        """작업 일시정지"""
        self._mutex.lock()
        self._is_paused = True
        self._mutex.unlock()
        self.status_signal.emit("일시정지됨")

    def resume(self) -> None:
        """작업 재개"""
        self._mutex.lock()
        self._is_paused = False
        self._pause_condition.wakeAll()
        self._mutex.unlock()
        self.status_signal.emit("재개됨")

    def stop(self) -> None:
        """작업 중지"""
        self._mutex.lock()
        self._stop_flag = True
        self._is_paused = False
        self._pause_condition.wakeAll()  # 일시정지 상태에서도 깨우기
        self._mutex.unlock()
        self.status_signal.emit("중지됨")

    def is_paused(self) -> bool:
        """일시정지 상태 확인"""
        return self._is_paused

    def is_running(self) -> bool:
        """실행 상태 확인"""
        return self._is_running

    def _check_pause(self) -> None:
        """일시정지 상태 확인 및 대기"""
        self._mutex.lock()
        while self._is_paused and not self._stop_flag:
            self._pause_condition.wait(self._mutex)
        self._mutex.unlock()

    def _check_domain_whois(self, domain: str) -> Tuple[str, str]:
        """
        WHOIS를 사용한 도메인 등록 여부 조회

        Args:
            domain: 조회할 도메인명

        Returns:
            (상태 문자열, 상세 정보)
        """
        if not WHOIS_AVAILABLE:
            return self._check_domain_socket(domain)

        try:
            w = whois.whois(domain)

            # WHOIS 응답 분석
            if w.domain_name is None:
                return ("사용 가능", "등록되지 않음")
            elif isinstance(w.domain_name, list):
                return ("사용 중", f"등록됨: {w.registrar or 'Unknown'}")
            elif w.domain_name:
                return ("사용 중", f"등록됨: {w.registrar or 'Unknown'}")
            else:
                return ("사용 가능", "등록되지 않음")

        except Exception as e:
            error_msg = str(e).lower()
            if "no match" in error_msg or "not found" in error_msg or "no entries found" in error_msg:
                return ("사용 가능", "등록되지 않음")
            elif "no whois server" in error_msg:
                return ("조회 불가", "WHOIS 서버 없음")
            elif "pywhois" in error_msg or "parse" in error_msg:
                # WHOIS 파싱 실패 시 소켓 방식으로 재시도
                return self._check_domain_socket(domain)
            else:
                return ("오류", str(e)[:50])

    def _check_domain_socket(self, domain: str) -> Tuple[str, str]:
        """
        소켓을 사용한 빠른 도메인 조회 (백업 방법)

        도메인의 DNS 레코드 존재 여부로 등록 상태를 추정합니다.

        Args:
            domain: 조회할 도메인명

        Returns:
            (상태 문자열, 상세 정보)
        """
        try:
            socket.setdefaulttimeout(3)
            socket.gethostbyname(domain)
            return ("사용 중", "DNS 레코드 존재")
        except socket.gaierror:
            # DNS 조회 실패 = 등록되지 않았거나 DNS 미설정
            return ("사용 가능 (추정)", "DNS 레코드 없음")
        except socket.timeout:
            return ("시간 초과", "응답 없음")
        except Exception as e:
            return ("오류", str(e)[:50])

    def run(self) -> None:
        """
        워커 스레드 메인 루프

        설정된 도메인들을 순차적으로 조회하며 결과를 시그널로 전송합니다.
        """
        self._is_running = True
        self._stop_flag = False

        if self._domains is None:
            self.error_signal.emit("도메인 목록이 설정되지 않았습니다.")
            self._is_running = False
            self.finished_signal.emit()
            return

        self.status_signal.emit("조회 시작...")

        current_index = 0

        try:
            for domain in self._domains:
                # 중지 플래그 확인
                if self._stop_flag:
                    self.status_signal.emit(f"사용자에 의해 중지됨 ({current_index}/{self._total_count})")
                    break

                # 일시정지 확인
                self._check_pause()

                # 다시 중지 플래그 확인 (일시정지 후 중지될 수 있음)
                if self._stop_flag:
                    self.status_signal.emit(f"사용자에 의해 중지됨 ({current_index}/{self._total_count})")
                    break

                current_index += 1

                # 도메인 정리 (공백 제거)
                domain = domain.strip()
                if not domain:
                    continue

                # 상태 업데이트
                self.status_signal.emit(f"조회 중: {domain}")

                # 도메인 조회 (WHOIS 우선, 실패 시 소켓)
                status, detail = self._check_domain_whois(domain)

                # 결과 시그널 전송
                domain_length = len(domain.split('.')[0])  # 확장자 제외 길이
                self.result_signal.emit(domain, status, domain_length)

                # 진행 상황 업데이트
                self.progress_signal.emit(current_index, self._total_count)

                # IP 차단 방지 딜레이 (마지막 항목 제외)
                if current_index < self._total_count and not self._stop_flag:
                    delay = random.uniform(self._min_delay, self._max_delay)
                    time.sleep(delay)

        except Exception as e:
            self.error_signal.emit(f"조회 중 오류 발생: {str(e)}")

        finally:
            self._is_running = False

            if self._stop_flag:
                self.status_signal.emit(f"중지됨 - {current_index}개 조회 완료")
            else:
                self.status_signal.emit(f"완료 - 총 {current_index}개 조회")

            self.finished_signal.emit()


class DomainGeneratorFactory:
    """
    도메인 조합 생성 팩토리 클래스

    다양한 모드에 따라 도메인 제너레이터를 생성합니다.
    메모리 효율성을 위해 리스트 대신 제너레이터를 사용합니다.
    """

    # 문자 집합 정의
    LOWERCASE = 'abcdefghijklmnopqrstuvwxyz'
    DIGITS = '0123456789'

    @staticmethod
    def from_file(file_path: str) -> Tuple[Iterator[str], int]:
        """
        파일에서 도메인 목록 로드

        Args:
            file_path: 도메인 목록 파일 경로

        Returns:
            (도메인 제너레이터, 전체 개수)
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            domains = [line.strip() for line in f if line.strip()]
        return iter(domains), len(domains)

    @staticmethod
    def from_keywords(
        core_keywords: list,
        prefixes: list,
        suffixes: list,
        extensions: list
    ) -> Tuple[Iterator[str], int]:
        """
        키워드 조합으로 도메인 생성

        Args:
            core_keywords: 핵심 키워드 리스트
            prefixes: 접두사 리스트
            suffixes: 접미사 리스트
            extensions: 확장자 리스트 (예: ['.com', '.net'])

        Returns:
            (도메인 제너레이터, 전체 개수)
        """
        domains = []

        # 빈 리스트 처리
        if not prefixes:
            prefixes = ['']
        if not suffixes:
            suffixes = ['']

        for core in core_keywords:
            for prefix in prefixes:
                for suffix in suffixes:
                    for ext in extensions:
                        domain = f"{prefix}{core}{suffix}{ext}"
                        domains.append(domain)

        return iter(domains), len(domains)

    @staticmethod
    def from_bruteforce(
        length: int,
        include_lowercase: bool = True,
        include_digits: bool = False,
        extensions: list = ['.com']
    ) -> Tuple[Iterator[str], int]:
        """
        완전 탐색 모드 - 지정된 길이의 모든 조합 생성

        메모리 효율성을 위해 제너레이터를 사용합니다.

        Args:
            length: 도메인 이름 길이 (확장자 제외)
            include_lowercase: 알파벳 소문자 포함 여부
            include_digits: 숫자 포함 여부
            extensions: 확장자 리스트

        Returns:
            (도메인 제너레이터, 전체 개수)
        """
        # 문자 집합 구성
        charset = ''
        if include_lowercase:
            charset += DomainGeneratorFactory.LOWERCASE
        if include_digits:
            charset += DomainGeneratorFactory.DIGITS

        if not charset:
            charset = DomainGeneratorFactory.LOWERCASE

        # 전체 개수 계산
        total_combinations = len(charset) ** length
        total_count = total_combinations * len(extensions)

        # 제너레이터 함수 정의
        def domain_generator():
            for combo in itertools.product(charset, repeat=length):
                name = ''.join(combo)
                for ext in extensions:
                    yield f"{name}{ext}"

        return domain_generator(), total_count

    @staticmethod
    def calculate_bruteforce_count(
        length: int,
        include_lowercase: bool = True,
        include_digits: bool = False,
        extension_count: int = 1
    ) -> int:
        """
        완전 탐색 모드의 예상 도메인 개수 계산

        Args:
            length: 도메인 이름 길이
            include_lowercase: 알파벳 포함 여부
            include_digits: 숫자 포함 여부
            extension_count: 확장자 개수

        Returns:
            예상 도메인 개수
        """
        charset_size = 0
        if include_lowercase:
            charset_size += 26
        if include_digits:
            charset_size += 10

        if charset_size == 0:
            charset_size = 26

        return (charset_size ** length) * extension_count
