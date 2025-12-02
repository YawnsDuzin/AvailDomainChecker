#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
All-in-One 도메인 체커 v1.0
============================
도메인 등록 여부를 조회하는 데스크톱 애플리케이션

주요 기능:
    - 파일 조회 모드: 텍스트 파일에서 도메인 목록 로드
    - 키워드 조합 모드: 키워드 조합으로 도메인 생성
    - 완전 탐색 모드: 지정 글자 수의 모든 조합 생성

설치 방법:
    pip install -r requirements.txt
    또는
    pip install PyQt5 python-whois

실행 방법:
    python main.py

개발자: AI Assistant
버전: 1.0.0
"""

import sys
import os

# 현재 디렉토리를 모듈 경로에 추가
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication, QStyleFactory
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from main_window import MainWindow


def setup_high_dpi() -> None:
    """
    고해상도 디스플레이 지원 설정

    4K 모니터 등에서 UI가 작게 보이는 문제를 방지합니다.
    """
    # Qt 5.6 이상에서 High DPI 스케일링 활성화
    if hasattr(Qt, 'AA_EnableHighDpiScaling'):
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    if hasattr(Qt, 'AA_UseHighDpiPixmaps'):
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)


def setup_style(app: QApplication) -> None:
    """
    애플리케이션 스타일 설정

    운영체제에 맞는 기본 스타일을 적용합니다.

    Args:
        app: QApplication 인스턴스
    """
    # 사용 가능한 스타일 확인 및 적용
    available_styles = QStyleFactory.keys()

    # 선호하는 스타일 순서
    preferred_styles = ['Fusion', 'Windows', 'WindowsVista']

    for style in preferred_styles:
        if style in available_styles:
            app.setStyle(style)
            break

    # 기본 폰트 설정
    font = QFont()
    font.setPointSize(10)
    app.setFont(font)

    # Fusion 스타일 사용 시 팔레트 커스터마이징
    if app.style().objectName().lower() == 'fusion':
        # 밝은 테마 유지 (추후 다크 테마 추가 가능)
        pass


def check_dependencies() -> bool:
    """
    필수 라이브러리 설치 여부 확인

    Returns:
        모든 의존성이 설치되어 있으면 True
    """
    missing = []

    try:
        import PyQt5
    except ImportError:
        missing.append("PyQt5")

    try:
        import whois
    except ImportError:
        missing.append("python-whois")

    if missing:
        print("=" * 50)
        print("경고: 다음 라이브러리가 설치되지 않았습니다:")
        for lib in missing:
            print(f"  - {lib}")
        print("\n설치 명령어:")
        print(f"  pip install {' '.join(missing)}")
        print("=" * 50)

        if "PyQt5" in missing:
            return False

    return True


def main() -> int:
    """
    애플리케이션 메인 진입점

    Returns:
        종료 코드 (0: 정상, 1: 에러)
    """
    # 의존성 확인
    if not check_dependencies():
        print("\n오류: PyQt5가 설치되지 않아 프로그램을 실행할 수 없습니다.")
        return 1

    # High DPI 설정 (QApplication 생성 전에 호출)
    setup_high_dpi()

    # 애플리케이션 생성
    app = QApplication(sys.argv)
    app.setApplicationName("All-in-One 도메인 체커")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("DomainChecker")

    # 스타일 설정
    setup_style(app)

    # 메인 윈도우 생성 및 표시
    window = MainWindow()
    window.show()

    # 이벤트 루프 실행
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
