"""
Виджет Dashboard — обзорная панель (macOS Dark стиль).
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QSizePolicy,
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from db import database as db
from gui.glass_effects import apply_card_shadow


class StatCard(QFrame):
    """Карточка статистики — macOS стиль."""

    def __init__(self, title: str, value: str = "0", accent_color: str = "#0A84FF", parent=None):
        super().__init__(parent)
        self.accent = accent_color
        self.setObjectName("statCard")
        self.setStyleSheet(f"""
            #statCard {{
                background-color: #2b2b2b;
                border: 1px solid #3d3d3d;
                border-radius: 10px;
                border-left: 3px solid {accent_color};
            }}
            #statCard:hover {{
                border-color: #4a4a4a;
            }}
        """)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(
            "color: #9a9a9a; font-size: 11px; font-weight: 600; "
            "text-transform: uppercase; background: transparent;"
        )
        layout.addWidget(self.title_label)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet(
            f"color: {accent_color}; font-size: 28px; font-weight: bold; background: transparent;"
        )
        layout.addWidget(self.value_label)

    def set_value(self, value: str):
        self.value_label.setText(value)


class DashboardWidget(QWidget):
    """Главная обзорная панель."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Обзор")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #e5e5e5;")
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(title)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(12)

        self.card_total = StatCard("Всего серверов", "0", "#0A84FF")
        self.card_online = StatCard("Онлайн", "0", "#30D158")
        self.card_offline = StatCard("Оффлайн", "0", "#FF453A")
        self.card_scans = StatCard("Сканирований", "0", "#FF9F0A")

        for card in [self.card_total, self.card_online, self.card_offline, self.card_scans]:
            cards_layout.addWidget(card, 1)

        layout.addLayout(cards_layout)

        scans_title = QLabel("История сканирований сети")
        scans_title.setStyleSheet(
            "font-size: 14px; font-weight: 600; color: #9a9a9a; margin-top: 4px;"
        )
        scans_title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(scans_title)

        self.scans_table = QTableWidget()
        self.scans_table.setColumnCount(5)
        self.scans_table.setHorizontalHeaderLabels([
            "Сеть", "Всего хостов", "Живых", "Недоступных", "Время (с)"
        ])
        self.scans_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.scans_table.setAlternatingRowColors(True)
        self.scans_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.scans_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.scans_table.verticalHeader().setVisible(False)
        self.scans_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.scans_table, 1)

    def refresh(self):
        servers = db.get_all_servers()
        online = 0
        offline = 0

        for s in servers:
            last = db.get_last_scan_result(s['id'])
            if last and last['is_alive']:
                online += 1
            elif last:
                offline += 1

        self.card_total.set_value(str(len(servers)))
        self.card_online.set_value(str(online))
        self.card_offline.set_value(str(offline))

        scans = db.get_network_scan_history(limit=100)
        self.card_scans.set_value(str(len(scans)))

        self.scans_table.setRowCount(len(scans))
        for i, scan in enumerate(scans):
            self.scans_table.setItem(i, 0, QTableWidgetItem(scan['network_cidr']))

            total_item = QTableWidgetItem(str(scan['hosts_total']))
            total_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.scans_table.setItem(i, 1, total_item)

            alive_item = QTableWidgetItem(str(scan['hosts_alive']))
            alive_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            alive_item.setForeground(QColor("#30D158"))
            self.scans_table.setItem(i, 2, alive_item)

            dead_item = QTableWidgetItem(str(scan['hosts_dead']))
            dead_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            dead_item.setForeground(QColor("#FF453A"))
            self.scans_table.setItem(i, 3, dead_item)

            dur_item = QTableWidgetItem(str(scan['scan_duration_sec']))
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.scans_table.setItem(i, 4, dur_item)
