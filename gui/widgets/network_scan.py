"""
Виджет сканирования сети — адаптивный, таблица на всё пространство.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QProgressBar,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from gui.workers import NetworkScanWorker
from db import database as db


class NetworkScanWidget(QWidget):
    """Виджет сканирования сети — адаптивный."""

    scan_finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Заголовок
        title = QLabel("Сканирование сети")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #ffffff;")
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(title)

        # Ввод параметров — одна строка
        input_layout = QHBoxLayout()
        input_layout.setSpacing(8)

        cidr_label = QLabel("Сеть (CIDR):")
        cidr_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        input_layout.addWidget(cidr_label)

        self.cidr_edit = QLineEdit()
        self.cidr_edit.setPlaceholderText("192.168.0.0/24")
        self.cidr_edit.setText("192.168.0.0/24")
        self.cidr_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.cidr_edit.setMaximumWidth(300)
        input_layout.addWidget(self.cidr_edit)

        self.scan_btn = QPushButton("Сканировать")
        self.scan_btn.setObjectName("btnPrimary")
        self.scan_btn.clicked.connect(self._start_scan)
        input_layout.addWidget(self.scan_btn)

        self.stop_btn = QPushButton("Остановить")
        self.stop_btn.setObjectName("btnDanger")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop_scan)
        input_layout.addWidget(self.stop_btn)

        input_layout.addStretch()
        layout.addLayout(input_layout)

        # Прогресс
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumHeight(6)
        layout.addWidget(self.progress_bar)

        self.progress_label = QLabel("")
        self.progress_label.setStyleSheet("color: #9a9a9a; font-size: 11px;")
        self.progress_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.progress_label)

        # Статистика — компактная строка
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(16)
        self.stat_total = QLabel("Всего: —")
        self.stat_alive = QLabel("Живых: —")
        self.stat_alive.setStyleSheet("color: #30D158;")
        self.stat_dead = QLabel("Недоступных: —")
        self.stat_dead.setStyleSheet("color: #FF453A;")
        self.stat_time = QLabel("Время: —")

        for lbl in [self.stat_total, self.stat_alive, self.stat_dead, self.stat_time]:
            lbl.setStyleSheet(lbl.styleSheet() + " font-size: 13px; font-weight: bold;")
            lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            stats_layout.addWidget(lbl)
        stats_layout.addStretch()
        layout.addLayout(stats_layout)

        # Таблица результатов — заполняет всё пространство
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(3)
        self.results_table.setHorizontalHeaderLabels(["IP-адрес", "Статус", "Время отклика (мс)"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.results_table.setSortingEnabled(True)
        self.results_table.verticalHeader().setVisible(False)
        self.results_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.results_table, 1)

    def _start_scan(self):
        cidr = self.cidr_edit.text().strip()
        if not cidr:
            QMessageBox.warning(self, "Ошибка", "Введите адрес сети в формате CIDR")
            return
        self.scan_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.results_table.setRowCount(0)
        self._worker = NetworkScanWorker(cidr)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _stop_scan(self):
        if self._worker and self._worker.isRunning():
            self._worker.terminate()
            self._worker.wait()
        self._reset_ui()

    def _on_progress(self, current, total, ip, is_alive):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        pct = round(current / total * 100) if total else 0
        status = "Онлайн" if is_alive else "Оффлайн"
        self.progress_label.setText(
            f"Сканирование: {current}/{total} ({pct}%)  |  {ip} — {status}"
        )

    def _on_finished(self, result: dict):
        self._reset_ui()
        self.stat_total.setText(f"Всего: {result['total_hosts']}")
        self.stat_alive.setText(f"Живых: {result['alive_count']}")
        self.stat_dead.setText(f"Недоступных: {result['dead_count']}")
        self.stat_time.setText(f"Время: {result['duration_sec']}с")

        all_hosts = []
        for h in result['alive']:
            all_hosts.append((h['ip'], True, h.get('response_time_ms')))
        for h in result['dead']:
            all_hosts.append((h['ip'], False, None))

        self.results_table.setRowCount(len(all_hosts))
        for i, (ip, alive, rtime) in enumerate(all_hosts):
            self.results_table.setItem(i, 0, QTableWidgetItem(ip))
            status_item = QTableWidgetItem("Онлайн" if alive else "Оффлайн")
            status_item.setForeground(QColor("#30D158") if alive else QColor("#FF453A"))
            self.results_table.setItem(i, 1, status_item)
            rtime_text = f"{rtime}" if rtime is not None else "—"
            self.results_table.setItem(i, 2, QTableWidgetItem(rtime_text))

        self.scan_finished.emit()

    def _on_error(self, error_msg: str):
        self._reset_ui()
        QMessageBox.critical(self, "Ошибка сканирования", error_msg)

    def _reset_ui(self):
        self.scan_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.progress_label.setText("")
