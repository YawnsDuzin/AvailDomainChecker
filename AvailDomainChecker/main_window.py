# -*- coding: utf-8 -*-
"""
All-in-One 도메인 체커 - 메인 윈도우 모듈
==========================================
PyQt5 기반의 도메인 등록 여부 조회 애플리케이션 GUI.

3개의 탭을 제공합니다:
    - Tab 1: 파일 조회 모드
    - Tab 2: 키워드 조합 모드
    - Tab 3: 글자 수 완전 탐색 모드

설치 필요 라이브러리:
    pip install PyQt5 python-whois
"""

import os
import csv
from datetime import datetime
from typing import Optional

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QLabel, QPushButton, QLineEdit, QTextEdit,
    QTableWidget, QTableWidgetItem, QProgressBar, QSpinBox,
    QCheckBox, QComboBox, QFileDialog, QMessageBox, QGroupBox,
    QHeaderView, QAbstractItemView, QSplitter, QFrame
)
from PyQt5.QtCore import Qt, pyqtSlot
from PyQt5.QtGui import QColor, QFont, QIcon

from workers import DomainCheckWorker, DomainGeneratorFactory


class MainWindow(QMainWindow):
    """
    메인 윈도우 클래스

    도메인 체커의 주요 GUI를 구성하고 사용자 상호작용을 처리합니다.
    """

    # 상태별 색상 정의
    STATUS_COLORS = {
        "사용 가능": QColor(46, 204, 113),      # 초록색
        "사용 가능 (추정)": QColor(46, 204, 113),  # 초록색
        "사용 중": QColor(231, 76, 60),          # 빨간색
        "오류": QColor(241, 196, 15),            # 노란색
        "조회 불가": QColor(149, 165, 166),      # 회색
        "시간 초과": QColor(241, 196, 15),       # 노란색
    }

    def __init__(self):
        """메인 윈도우 초기화"""
        super().__init__()

        # 윈도우 기본 설정
        self.setWindowTitle("All-in-One 도메인 체커 v1.0")
        self.setMinimumSize(900, 700)
        self.resize(1000, 800)

        # 워커 스레드
        self._worker: Optional[DomainCheckWorker] = None

        # 파일 경로 저장
        self._current_file_path: str = ""

        # 결과 저장 리스트
        self._results: list = []

        # UI 초기화
        self._init_ui()

    def _init_ui(self) -> None:
        """UI 컴포넌트 초기화"""
        # 중앙 위젯
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 메인 레이아웃
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)

        # 스플리터로 상단(탭)과 하단(결과) 분리
        splitter = QSplitter(Qt.Vertical)

        # === 상단: 탭 위젯 ===
        self._tab_widget = QTabWidget()
        self._tab_widget.setMinimumHeight(400)

        # Tab 1: 파일 조회 모드
        self._create_file_tab()

        # Tab 2: 키워드 조합 모드
        self._create_keyword_tab()

        # Tab 3: 글자 수 완전 탐색 모드
        self._create_bruteforce_tab()

        splitter.addWidget(self._tab_widget)

        # === 하단: 공통 영역 ===
        bottom_widget = QWidget()
        bottom_layout = QVBoxLayout(bottom_widget)
        bottom_layout.setSpacing(8)

        # 제어 버튼 그룹
        self._create_control_buttons(bottom_layout)

        # 진행 상황 표시
        self._create_progress_section(bottom_layout)

        # 결과 테이블
        self._create_result_table(bottom_layout)

        # 내보내기 버튼
        self._create_export_section(bottom_layout)

        splitter.addWidget(bottom_widget)

        # 스플리터 비율 설정
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)

        main_layout.addWidget(splitter)

        # 상태바 설정
        self.statusBar().showMessage("준비됨")

    def _create_file_tab(self) -> None:
        """Tab 1: 파일 조회 모드 생성"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)

        # 설명 라벨
        desc_label = QLabel(
            "📁 파일 조회 모드\n"
            "도메인 목록이 담긴 텍스트 파일을 불러와 일괄 조회합니다.\n"
            "파일 형식: 한 줄에 하나의 도메인 (예: example.com)"
        )
        desc_label.setStyleSheet("color: #555; padding: 10px; background: #f5f5f5; border-radius: 5px;")
        layout.addWidget(desc_label)

        # 파일 선택 영역
        file_group = QGroupBox("파일 선택")
        file_layout = QHBoxLayout(file_group)

        self._file_path_edit = QLineEdit()
        self._file_path_edit.setPlaceholderText("파일 경로가 여기에 표시됩니다...")
        self._file_path_edit.setReadOnly(True)
        file_layout.addWidget(self._file_path_edit, stretch=3)

        self._browse_btn = QPushButton("📂 파일 불러오기")
        self._browse_btn.setMinimumWidth(120)
        self._browse_btn.clicked.connect(self._on_browse_file)
        file_layout.addWidget(self._browse_btn)

        layout.addWidget(file_group)

        # 파일 미리보기
        preview_group = QGroupBox("파일 미리보기 (처음 10줄)")
        preview_layout = QVBoxLayout(preview_group)

        self._file_preview = QTextEdit()
        self._file_preview.setReadOnly(True)
        self._file_preview.setMaximumHeight(120)
        self._file_preview.setPlaceholderText("파일을 불러오면 미리보기가 표시됩니다...")
        preview_layout.addWidget(self._file_preview)

        layout.addWidget(preview_group)

        # 조회 시작 버튼
        self._file_start_btn = QPushButton("🚀 파일 조회 시작")
        self._file_start_btn.setMinimumHeight(40)
        self._file_start_btn.setEnabled(False)
        self._file_start_btn.clicked.connect(self._on_start_file_mode)
        layout.addWidget(self._file_start_btn)

        layout.addStretch()
        self._tab_widget.addTab(tab, "📁 파일 조회")

    def _create_keyword_tab(self) -> None:
        """Tab 2: 키워드 조합 모드 생성"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)

        # 설명 라벨
        desc_label = QLabel(
            "🔤 키워드 조합 모드\n"
            "핵심 키워드와 접두사/접미사를 조합하여 도메인을 생성합니다.\n"
            "여러 개 입력 시 쉼표(,)로 구분하세요."
        )
        desc_label.setStyleSheet("color: #555; padding: 10px; background: #f5f5f5; border-radius: 5px;")
        layout.addWidget(desc_label)

        # 키워드 입력 영역
        input_group = QGroupBox("키워드 입력")
        input_layout = QGridLayout(input_group)
        input_layout.setSpacing(10)

        # 핵심 키워드
        input_layout.addWidget(QLabel("핵심 키워드 *:"), 0, 0)
        self._core_keywords_edit = QLineEdit()
        self._core_keywords_edit.setPlaceholderText("예: shop, store, market")
        input_layout.addWidget(self._core_keywords_edit, 0, 1)

        # 접두사
        input_layout.addWidget(QLabel("접두사 (선택):"), 1, 0)
        self._prefix_edit = QLineEdit()
        self._prefix_edit.setPlaceholderText("예: my, the, best")
        input_layout.addWidget(self._prefix_edit, 1, 1)

        # 접미사
        input_layout.addWidget(QLabel("접미사 (선택):"), 2, 0)
        self._suffix_edit = QLineEdit()
        self._suffix_edit.setPlaceholderText("예: hub, zone, 365")
        input_layout.addWidget(self._suffix_edit, 2, 1)

        # 확장자 선택
        input_layout.addWidget(QLabel("확장자:"), 3, 0)
        ext_layout = QHBoxLayout()
        self._keyword_ext_checks = {}
        for ext in ['.com', '.net', '.org', '.kr', '.co.kr']:
            cb = QCheckBox(ext)
            if ext == '.com':
                cb.setChecked(True)
            self._keyword_ext_checks[ext] = cb
            ext_layout.addWidget(cb)
        ext_layout.addStretch()
        input_layout.addLayout(ext_layout, 3, 1)

        layout.addWidget(input_group)

        # 예상 조합 수 표시
        self._keyword_count_label = QLabel("예상 조합 수: 0개")
        self._keyword_count_label.setStyleSheet("font-weight: bold; color: #3498db;")
        layout.addWidget(self._keyword_count_label)

        # 조회 시작 버튼
        self._keyword_start_btn = QPushButton("🚀 키워드 조합 조회 시작")
        self._keyword_start_btn.setMinimumHeight(40)
        self._keyword_start_btn.clicked.connect(self._on_start_keyword_mode)
        layout.addWidget(self._keyword_start_btn)

        # 입력 변경 시 예상 개수 업데이트
        self._core_keywords_edit.textChanged.connect(self._update_keyword_count)
        self._prefix_edit.textChanged.connect(self._update_keyword_count)
        self._suffix_edit.textChanged.connect(self._update_keyword_count)
        for cb in self._keyword_ext_checks.values():
            cb.stateChanged.connect(self._update_keyword_count)

        layout.addStretch()
        self._tab_widget.addTab(tab, "🔤 키워드 조합")

    def _create_bruteforce_tab(self) -> None:
        """Tab 3: 글자 수 완전 탐색 모드 생성"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)

        # 설명 라벨
        desc_label = QLabel(
            "🔢 글자 수 완전 탐색 모드\n"
            "지정된 글자 수의 모든 가능한 조합을 자동 생성하여 조회합니다.\n"
            "⚠️ 주의: 4글자 이상은 수십만 개 이상이므로 시간이 매우 오래 걸립니다!"
        )
        desc_label.setStyleSheet("color: #555; padding: 10px; background: #fff3cd; border-radius: 5px;")
        layout.addWidget(desc_label)

        # 설정 영역
        settings_group = QGroupBox("탐색 설정")
        settings_group.setMinimumHeight(120)
        settings_layout = QVBoxLayout(settings_group)
        settings_layout.setSpacing(8)
        settings_layout.setContentsMargins(10, 20, 10, 10)

        # 글자 수 선택
        length_row = QHBoxLayout()
        length_row.addWidget(QLabel("글자 수:"))
        self._length_spinbox = QSpinBox()
        self._length_spinbox.setRange(1, 6)
        self._length_spinbox.setValue(3)
        self._length_spinbox.setMinimumWidth(80)
        self._length_spinbox.setMinimumHeight(25)
        length_row.addWidget(self._length_spinbox)
        length_row.addStretch()
        settings_layout.addLayout(length_row)

        # 문자 집합 선택
        charset_row = QHBoxLayout()
        charset_row.addWidget(QLabel("문자 집합:"))
        self._lowercase_check = QCheckBox("알파벳 소문자 (a-z)")
        self._lowercase_check.setChecked(True)
        self._digits_check = QCheckBox("숫자 (0-9)")
        charset_row.addWidget(self._lowercase_check)
        charset_row.addWidget(self._digits_check)
        charset_row.addStretch()
        settings_layout.addLayout(charset_row)

        # 확장자 선택
        ext_row = QHBoxLayout()
        ext_row.addWidget(QLabel("확장자:"))
        self._bruteforce_ext_combo = QComboBox()
        self._bruteforce_ext_combo.addItems(['.com', '.net', '.org', '.kr', '.co.kr', '.io', '.ai'])
        self._bruteforce_ext_combo.setMinimumWidth(100)
        self._bruteforce_ext_combo.setMinimumHeight(25)
        ext_row.addWidget(self._bruteforce_ext_combo)
        ext_row.addStretch()
        settings_layout.addLayout(ext_row)

        layout.addWidget(settings_group)

        # 예상 도메인 수 표시 (경고 포함)
        count_frame = QFrame()
        count_frame.setStyleSheet("background: #f8f9fa; border-radius: 5px; padding: 10px;")
        count_layout = QVBoxLayout(count_frame)

        self._bruteforce_count_label = QLabel("예상 도메인 수: 17,576개")
        self._bruteforce_count_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        count_layout.addWidget(self._bruteforce_count_label)

        self._bruteforce_warning_label = QLabel("")
        self._bruteforce_warning_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
        count_layout.addWidget(self._bruteforce_warning_label)

        self._bruteforce_time_label = QLabel("")
        self._bruteforce_time_label.setStyleSheet("color: #7f8c8d;")
        count_layout.addWidget(self._bruteforce_time_label)

        layout.addWidget(count_frame)

        # 조회 시작 버튼
        self._bruteforce_start_btn = QPushButton("🚀 완전 탐색 시작")
        self._bruteforce_start_btn.setMinimumHeight(40)
        self._bruteforce_start_btn.clicked.connect(self._on_start_bruteforce_mode)
        layout.addWidget(self._bruteforce_start_btn)

        # 설정 변경 시 예상 개수 업데이트
        self._length_spinbox.valueChanged.connect(self._update_bruteforce_count)
        self._lowercase_check.stateChanged.connect(self._update_bruteforce_count)
        self._digits_check.stateChanged.connect(self._update_bruteforce_count)
        self._bruteforce_ext_combo.currentIndexChanged.connect(self._update_bruteforce_count)

        # 초기 개수 표시
        self._update_bruteforce_count()

        layout.addStretch()
        self._tab_widget.addTab(tab, "🔢 완전 탐색")

    def _create_control_buttons(self, parent_layout: QVBoxLayout) -> None:
        """제어 버튼 생성"""
        control_group = QGroupBox("제어")
        control_layout = QHBoxLayout(control_group)

        self._start_btn = QPushButton("▶ 시작")
        self._start_btn.setMinimumWidth(80)
        self._start_btn.setEnabled(False)
        control_layout.addWidget(self._start_btn)

        self._pause_btn = QPushButton("⏸ 일시정지")
        self._pause_btn.setMinimumWidth(80)
        self._pause_btn.setEnabled(False)
        self._pause_btn.clicked.connect(self._on_pause_resume)
        control_layout.addWidget(self._pause_btn)

        self._stop_btn = QPushButton("⏹ 중지")
        self._stop_btn.setMinimumWidth(80)
        self._stop_btn.setEnabled(False)
        self._stop_btn.clicked.connect(self._on_stop)
        control_layout.addWidget(self._stop_btn)

        control_layout.addStretch()

        # 결과 초기화 버튼
        self._clear_btn = QPushButton("🗑 결과 초기화")
        self._clear_btn.clicked.connect(self._on_clear_results)
        control_layout.addWidget(self._clear_btn)

        parent_layout.addWidget(control_group)

    def _create_progress_section(self, parent_layout: QVBoxLayout) -> None:
        """진행 상황 섹션 생성"""
        progress_layout = QHBoxLayout()

        # 진행률 바
        self._progress_bar = QProgressBar()
        self._progress_bar.setMinimum(0)
        self._progress_bar.setMaximum(100)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(True)
        self._progress_bar.setFormat("%p%")
        progress_layout.addWidget(self._progress_bar, stretch=3)

        # 진행 개수 표시
        self._progress_label = QLabel("0 / 0")
        self._progress_label.setMinimumWidth(100)
        self._progress_label.setAlignment(Qt.AlignCenter)
        self._progress_label.setStyleSheet("font-weight: bold;")
        progress_layout.addWidget(self._progress_label)

        # 상태 라벨
        self._status_label = QLabel("준비됨")
        self._status_label.setMinimumWidth(150)
        self._status_label.setStyleSheet("color: #555;")
        progress_layout.addWidget(self._status_label)

        parent_layout.addLayout(progress_layout)

    def _create_result_table(self, parent_layout: QVBoxLayout) -> None:
        """결과 테이블 생성"""
        result_group = QGroupBox("조회 결과")
        result_layout = QVBoxLayout(result_group)

        self._result_table = QTableWidget()
        self._result_table.setColumnCount(4)
        self._result_table.setHorizontalHeaderLabels(['도메인명', '상태', '길이', '조회 시간'])

        # 테이블 설정
        self._result_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._result_table.setAlternatingRowColors(True)
        self._result_table.setSortingEnabled(True)

        # 컬럼 너비 설정
        header = self._result_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)

        result_layout.addWidget(self._result_table)
        parent_layout.addWidget(result_group)

    def _create_export_section(self, parent_layout: QVBoxLayout) -> None:
        """내보내기 섹션 생성"""
        export_layout = QHBoxLayout()

        # 필터 옵션
        export_layout.addWidget(QLabel("필터:"))

        self._filter_available_check = QCheckBox("사용 가능만")
        export_layout.addWidget(self._filter_available_check)

        export_layout.addStretch()

        # 통계 라벨
        self._stats_label = QLabel("총 0개 | 사용 가능: 0개 | 사용 중: 0개")
        self._stats_label.setStyleSheet("color: #555;")
        export_layout.addWidget(self._stats_label)

        export_layout.addStretch()

        # 내보내기 버튼
        self._export_csv_btn = QPushButton("📥 CSV 저장")
        self._export_csv_btn.clicked.connect(self._on_export_csv)
        export_layout.addWidget(self._export_csv_btn)

        self._export_available_btn = QPushButton("📥 사용 가능 도메인만 저장")
        self._export_available_btn.clicked.connect(self._on_export_available)
        export_layout.addWidget(self._export_available_btn)

        parent_layout.addLayout(export_layout)

    # ========================
    # 이벤트 핸들러
    # ========================

    def _on_browse_file(self) -> None:
        """파일 불러오기 버튼 클릭"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "도메인 목록 파일 선택",
            "",
            "텍스트 파일 (*.txt);;모든 파일 (*.*)"
        )

        if file_path:
            self._current_file_path = file_path
            self._file_path_edit.setText(file_path)

            # 파일 미리보기 표시
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()[:10]
                    preview = ''.join(lines)
                    self._file_preview.setText(preview)

                    total_lines = sum(1 for line in open(file_path, 'r', encoding='utf-8') if line.strip())
                    self._file_preview.append(f"\n... (총 {total_lines}개 도메인)")

                self._file_start_btn.setEnabled(True)
            except Exception as e:
                QMessageBox.warning(self, "파일 오류", f"파일을 읽을 수 없습니다:\n{str(e)}")

    def _on_start_file_mode(self) -> None:
        """파일 조회 모드 시작"""
        if not self._current_file_path:
            QMessageBox.warning(self, "경고", "파일을 먼저 선택해주세요.")
            return

        try:
            domains, total_count = DomainGeneratorFactory.from_file(self._current_file_path)
            self._start_worker(domains, total_count)
        except Exception as e:
            QMessageBox.critical(self, "오류", f"파일 처리 중 오류:\n{str(e)}")

    def _on_start_keyword_mode(self) -> None:
        """키워드 조합 모드 시작"""
        # 핵심 키워드 확인
        core_text = self._core_keywords_edit.text().strip()
        if not core_text:
            QMessageBox.warning(self, "경고", "핵심 키워드를 입력해주세요.")
            return

        # 입력값 파싱
        core_keywords = [k.strip() for k in core_text.split(',') if k.strip()]
        prefixes = [p.strip() for p in self._prefix_edit.text().split(',') if p.strip()]
        suffixes = [s.strip() for s in self._suffix_edit.text().split(',') if s.strip()]

        # 선택된 확장자
        extensions = [ext for ext, cb in self._keyword_ext_checks.items() if cb.isChecked()]
        if not extensions:
            QMessageBox.warning(self, "경고", "최소 하나의 확장자를 선택해주세요.")
            return

        try:
            domains, total_count = DomainGeneratorFactory.from_keywords(
                core_keywords, prefixes, suffixes, extensions
            )
            self._start_worker(domains, total_count)
        except Exception as e:
            QMessageBox.critical(self, "오류", f"조합 생성 중 오류:\n{str(e)}")

    def _on_start_bruteforce_mode(self) -> None:
        """완전 탐색 모드 시작"""
        length = self._length_spinbox.value()
        include_lowercase = self._lowercase_check.isChecked()
        include_digits = self._digits_check.isChecked()

        if not include_lowercase and not include_digits:
            QMessageBox.warning(self, "경고", "최소 하나의 문자 집합을 선택해주세요.")
            return

        # 예상 개수 확인 및 경고
        total_count = DomainGeneratorFactory.calculate_bruteforce_count(
            length, include_lowercase, include_digits, 1
        )

        if total_count > 10000:
            reply = QMessageBox.question(
                self,
                "대량 조회 경고",
                f"총 {total_count:,}개의 도메인을 조회합니다.\n"
                f"예상 소요 시간: 약 {total_count}초 이상\n\n"
                "계속하시겠습니까?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.No:
                return

        extensions = [self._bruteforce_ext_combo.currentText()]

        try:
            domains, total_count = DomainGeneratorFactory.from_bruteforce(
                length, include_lowercase, include_digits, extensions
            )
            self._start_worker(domains, total_count)
        except Exception as e:
            QMessageBox.critical(self, "오류", f"조합 생성 중 오류:\n{str(e)}")

    def _start_worker(self, domains, total_count: int) -> None:
        """워커 스레드 시작"""
        # 기존 워커가 있으면 정리
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait()

        # 새 워커 생성
        self._worker = DomainCheckWorker()
        self._worker.set_domains(domains, total_count)

        # 시그널 연결
        self._worker.progress_signal.connect(self._on_progress_update)
        self._worker.result_signal.connect(self._on_result_received)
        self._worker.finished_signal.connect(self._on_worker_finished)
        self._worker.error_signal.connect(self._on_worker_error)
        self._worker.status_signal.connect(self._on_status_update)

        # UI 상태 업데이트
        self._progress_bar.setMaximum(total_count)
        self._progress_bar.setValue(0)
        self._progress_label.setText(f"0 / {total_count:,}")

        self._pause_btn.setEnabled(True)
        self._stop_btn.setEnabled(True)
        self._pause_btn.setText("⏸ 일시정지")

        # 시작 버튼들 비활성화
        self._file_start_btn.setEnabled(False)
        self._keyword_start_btn.setEnabled(False)
        self._bruteforce_start_btn.setEnabled(False)

        # 워커 시작
        self._worker.start()

    def _on_pause_resume(self) -> None:
        """일시정지/재개 버튼 클릭"""
        if self._worker and self._worker.isRunning():
            if self._worker.is_paused():
                self._worker.resume()
                self._pause_btn.setText("⏸ 일시정지")
            else:
                self._worker.pause()
                self._pause_btn.setText("▶ 재개")

    def _on_stop(self) -> None:
        """중지 버튼 클릭"""
        if self._worker and self._worker.isRunning():
            reply = QMessageBox.question(
                self,
                "중지 확인",
                "조회를 중지하시겠습니까?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self._worker.stop()

    def _on_clear_results(self) -> None:
        """결과 초기화"""
        self._result_table.setRowCount(0)
        self._results.clear()
        self._progress_bar.setValue(0)
        self._progress_label.setText("0 / 0")
        self._update_stats()
        self.statusBar().showMessage("결과 초기화됨")

    @pyqtSlot(int, int)
    def _on_progress_update(self, current: int, total: int) -> None:
        """진행 상황 업데이트"""
        self._progress_bar.setValue(current)
        self._progress_label.setText(f"{current:,} / {total:,}")

        # 백분율 계산
        if total > 0:
            percent = int((current / total) * 100)
            self._progress_bar.setFormat(f"{percent}%")

    @pyqtSlot(str, str, int)
    def _on_result_received(self, domain: str, status: str, length: int) -> None:
        """조회 결과 수신"""
        # 현재 시간
        timestamp = datetime.now().strftime("%H:%M:%S")

        # 결과 저장
        self._results.append({
            'domain': domain,
            'status': status,
            'length': length,
            'time': timestamp
        })

        # 테이블에 추가
        row = self._result_table.rowCount()
        self._result_table.insertRow(row)

        # 도메인명
        domain_item = QTableWidgetItem(domain)
        self._result_table.setItem(row, 0, domain_item)

        # 상태 (색상 적용)
        status_item = QTableWidgetItem(status)
        if status in self.STATUS_COLORS:
            status_item.setBackground(self.STATUS_COLORS[status])
            if status in ["사용 가능", "사용 가능 (추정)"]:
                status_item.setForeground(QColor(255, 255, 255))
                domain_item.setBackground(QColor(232, 245, 233))
        self._result_table.setItem(row, 1, status_item)

        # 길이
        length_item = QTableWidgetItem(str(length))
        length_item.setTextAlignment(Qt.AlignCenter)
        self._result_table.setItem(row, 2, length_item)

        # 시간
        time_item = QTableWidgetItem(timestamp)
        time_item.setTextAlignment(Qt.AlignCenter)
        self._result_table.setItem(row, 3, time_item)

        # 스크롤 이동
        self._result_table.scrollToBottom()

        # 통계 업데이트
        self._update_stats()

    @pyqtSlot()
    def _on_worker_finished(self) -> None:
        """워커 완료"""
        self._pause_btn.setEnabled(False)
        self._stop_btn.setEnabled(False)

        # 시작 버튼들 활성화
        if self._current_file_path:
            self._file_start_btn.setEnabled(True)
        self._keyword_start_btn.setEnabled(True)
        self._bruteforce_start_btn.setEnabled(True)

        self.statusBar().showMessage("조회 완료")

    @pyqtSlot(str)
    def _on_worker_error(self, error_msg: str) -> None:
        """워커 에러"""
        QMessageBox.warning(self, "오류", error_msg)

    @pyqtSlot(str)
    def _on_status_update(self, status: str) -> None:
        """상태 업데이트"""
        self._status_label.setText(status)
        self.statusBar().showMessage(status)

    def _update_keyword_count(self) -> None:
        """키워드 조합 예상 개수 업데이트"""
        core_count = len([k for k in self._core_keywords_edit.text().split(',') if k.strip()])
        prefix_count = max(1, len([p for p in self._prefix_edit.text().split(',') if p.strip()]))
        suffix_count = max(1, len([s for s in self._suffix_edit.text().split(',') if s.strip()]))
        ext_count = sum(1 for cb in self._keyword_ext_checks.values() if cb.isChecked())

        total = core_count * prefix_count * suffix_count * max(1, ext_count)
        self._keyword_count_label.setText(f"예상 조합 수: {total:,}개")

    def _update_bruteforce_count(self) -> None:
        """완전 탐색 예상 개수 업데이트"""
        length = self._length_spinbox.value()
        include_lowercase = self._lowercase_check.isChecked()
        include_digits = self._digits_check.isChecked()

        total = DomainGeneratorFactory.calculate_bruteforce_count(
            length, include_lowercase, include_digits, 1
        )

        self._bruteforce_count_label.setText(f"예상 도메인 수: {total:,}개")

        # 경고 메시지
        if total > 100000:
            self._bruteforce_warning_label.setText(
                "⚠️ 경고: 10만 개 이상! 매우 오랜 시간이 소요됩니다."
            )
        elif total > 10000:
            self._bruteforce_warning_label.setText(
                "⚠️ 주의: 1만 개 이상으로 상당한 시간이 소요됩니다."
            )
        else:
            self._bruteforce_warning_label.setText("")

        # 예상 소요 시간 (평균 1초/도메인 가정)
        if total > 0:
            hours = total // 3600
            minutes = (total % 3600) // 60
            if hours > 0:
                self._bruteforce_time_label.setText(f"예상 소요 시간: 약 {hours}시간 {minutes}분")
            elif minutes > 0:
                self._bruteforce_time_label.setText(f"예상 소요 시간: 약 {minutes}분")
            else:
                self._bruteforce_time_label.setText(f"예상 소요 시간: 약 {total}초")

    def _update_stats(self) -> None:
        """통계 업데이트"""
        total = len(self._results)
        available = sum(1 for r in self._results if "사용 가능" in r['status'])
        in_use = sum(1 for r in self._results if r['status'] == "사용 중")

        self._stats_label.setText(
            f"총 {total:,}개 | 사용 가능: {available:,}개 | 사용 중: {in_use:,}개"
        )

    def _on_export_csv(self) -> None:
        """전체 결과 CSV 저장"""
        if not self._results:
            QMessageBox.warning(self, "경고", "저장할 결과가 없습니다.")
            return

        self._export_results(self._results, "domain_check_results")

    def _on_export_available(self) -> None:
        """사용 가능 도메인만 CSV 저장"""
        available_results = [r for r in self._results if "사용 가능" in r['status']]

        if not available_results:
            QMessageBox.warning(self, "경고", "사용 가능한 도메인이 없습니다.")
            return

        self._export_results(available_results, "available_domains")

    def _export_results(self, results: list, default_name: str) -> None:
        """결과를 CSV 파일로 저장"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"{default_name}_{timestamp}.csv"

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "결과 저장",
            default_filename,
            "CSV 파일 (*.csv);;모든 파일 (*.*)"
        )

        if file_path:
            try:
                with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
                    writer = csv.DictWriter(f, fieldnames=['domain', 'status', 'length', 'time'])
                    writer.writeheader()
                    writer.writerows(results)

                QMessageBox.information(
                    self,
                    "저장 완료",
                    f"결과가 저장되었습니다:\n{file_path}\n\n총 {len(results):,}개 항목"
                )
            except Exception as e:
                QMessageBox.critical(self, "저장 오류", f"파일 저장 중 오류:\n{str(e)}")

    def closeEvent(self, event) -> None:
        """윈도우 닫기 이벤트"""
        # 워커가 실행 중이면 중지
        if self._worker and self._worker.isRunning():
            reply = QMessageBox.question(
                self,
                "종료 확인",
                "조회가 진행 중입니다. 종료하시겠습니까?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self._worker.stop()
                self._worker.wait()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
