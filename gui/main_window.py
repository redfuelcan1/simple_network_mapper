"""
Главное окно приложения Network Mapper.
macOS Dark Mode стиль.
Автомониторинг, системный трей, расширенная навигация.
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QStackedWidget, QPushButton, QLabel, QFrame,
    QStatusBar, QSplitter, QSizePolicy, QSystemTrayIcon,
    QMenu, QApplication, QCheckBox
)
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QFont, QIcon, QPixmap, QPainter, QColor

from gui.styles import DARK_THEME
from gui.widgets.dashboard import DashboardWidget
from gui.widgets.server_list import ServerListWidget
from gui.widgets.server_detail import ServerDetailWidget
from gui.widgets.network_scan import NetworkScanWidget
from gui.widgets.network_map import NetworkMapWidget
from gui.widgets.action_history import ActionHistoryWidget
from gui.widgets.ssh_terminal import SSHTerminalWidget
from gui.widgets.performance_charts import PerformanceChartsWidget
from gui.widgets.export_report import ExportReportWidget
from gui.workers import AutoMonitorWorker


def _create_tray_icon_pixmap():
    """Создать иконку для системного трея — синий круг."""
    pix = QPixmap(32, 32)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#0A84FF"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(2, 2, 28, 28)
    p.setPen(QColor("#ffffff"))
    p.setFont(QFont("sans-serif", 14, QFont.Weight.Bold))
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "N")
    p.end()
    return pix


class MainWindow(QMainWindow):
    """Главное окно приложения — macOS Dark Mode."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Network Mapper — Мониторинг серверов")
        self.setMinimumSize(900, 550)
        self.resize(1400, 850)
        self.setStyleSheet(DARK_THEME)

        self._monitor_worker = None
        self._monitor_interval = 60  # секунд

        self._build_ui()
        self._connect_signals()
        self._setup_tray()
        self._setup_auto_monitor()
        self._show_page("dashboard")

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        main_splitter.setHandleWidth(1)
        main_splitter.setChildrenCollapsible(False)

        # ===================== SIDEBAR =====================
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        sidebar.setMinimumWidth(180)
        sidebar.setMaximumWidth(300)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        # Логотип
        logo_frame = QFrame()
        logo_frame.setStyleSheet("""
            background-color: #262626;
            border-bottom: 1px solid #3d3d3d;
        """)
        logo_layout = QVBoxLayout(logo_frame)
        logo_layout.setContentsMargins(16, 14, 16, 14)
        logo_layout.setSpacing(3)

        app_title = QLabel("Network Mapper")
        app_title.setStyleSheet(
            "color: #0A84FF; font-size: 16px; font-weight: bold; "
            "background: transparent;"
        )
        logo_layout.addWidget(app_title)

        app_subtitle = QLabel("Мониторинг v3.0")
        app_subtitle.setStyleSheet(
            "color: #6e6e6e; font-size: 10px; background: transparent;"
        )
        logo_layout.addWidget(app_subtitle)

        sidebar_layout.addWidget(logo_frame)

        # Навигация
        nav_frame = QFrame()
        nav_frame.setStyleSheet("background-color: #2b2b2b;")
        nav_layout = QVBoxLayout(nav_frame)
        nav_layout.setContentsMargins(0, 10, 0, 10)
        nav_layout.setSpacing(2)

        nav_label = QLabel("  НАВИГАЦИЯ")
        nav_label.setStyleSheet(
            "color: #6e6e6e; font-size: 9px; font-weight: bold; "
            "padding: 6px 14px; letter-spacing: 1px; background: transparent;"
        )
        nav_layout.addWidget(nav_label)

        self.nav_buttons = {}
        nav_items = [
            ("dashboard",    "  Обзор"),
            ("map",          "  Карта сети"),
            ("servers",      "  Серверы"),
            ("scan",         "  Сканирование"),
            ("terminal",     "  SSH-терминал"),
            ("performance",  "  Производительность"),
            ("export",       "  Экспорт отчётов"),
            ("history",      "  История"),
        ]

        for key, text in nav_items:
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, k=key: self._show_page(k))
            nav_layout.addWidget(btn)
            self.nav_buttons[key] = btn

        # Разделитель
        sep = QLabel("  МОНИТОРИНГ")
        sep.setStyleSheet(
            "color: #6e6e6e; font-size: 9px; font-weight: bold; "
            "padding: 12px 14px 6px; letter-spacing: 1px; background: transparent;"
        )
        nav_layout.addWidget(sep)

        # Авто-мониторинг toggle
        self.auto_monitor_btn = QPushButton("  Авто-мониторинг: ВЫКЛ")
        self.auto_monitor_btn.setCheckable(True)
        self.auto_monitor_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.auto_monitor_btn.clicked.connect(self._toggle_auto_monitor)
        nav_layout.addWidget(self.auto_monitor_btn)

        self.monitor_status_label = QLabel("  Ожидание...")
        self.monitor_status_label.setStyleSheet(
            "color: #6e6e6e; font-size: 10px; padding: 2px 14px; background: transparent;"
        )
        nav_layout.addWidget(self.monitor_status_label)

        nav_layout.addStretch()

        info_label = QLabel("  SQLite + SSH + Docker + SNMP")
        info_label.setStyleSheet(
            "color: #555555; font-size: 9px; padding: 6px 14px; background: transparent;"
        )
        nav_layout.addWidget(info_label)

        sidebar_layout.addWidget(nav_frame, 1)
        main_splitter.addWidget(sidebar)

        # ===================== CONTENT AREA =====================
        content_area = QWidget()
        content_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.pages = QStackedWidget()
        self.pages.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # Страница 0: Dashboard
        self.dashboard = DashboardWidget()
        self.pages.addWidget(self.dashboard)

        # Страница 1: Карта сети
        self.network_map = NetworkMapWidget()
        self.pages.addWidget(self.network_map)

        # Страница 2: Серверы (список + детали)
        servers_page = QWidget()
        servers_page.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        servers_layout = QHBoxLayout(servers_page)
        servers_layout.setContentsMargins(0, 0, 0, 0)
        servers_layout.setSpacing(0)

        server_splitter = QSplitter(Qt.Orientation.Horizontal)
        server_splitter.setHandleWidth(1)
        server_splitter.setChildrenCollapsible(False)

        self.server_list = ServerListWidget()
        self.server_list.setMinimumWidth(220)
        server_splitter.addWidget(self.server_list)

        self.server_detail = ServerDetailWidget()
        server_splitter.addWidget(self.server_detail)

        server_splitter.setStretchFactor(0, 0)
        server_splitter.setStretchFactor(1, 1)
        server_splitter.setSizes([280, 800])

        servers_layout.addWidget(server_splitter)
        self.pages.addWidget(servers_page)

        # Страница 3: Сканирование сети
        self.network_scan = NetworkScanWidget()
        self.pages.addWidget(self.network_scan)

        # Страница 4: SSH-терминал
        self.ssh_terminal = SSHTerminalWidget()
        self.pages.addWidget(self.ssh_terminal)

        # Страница 5: Производительность
        self.performance = PerformanceChartsWidget()
        self.pages.addWidget(self.performance)

        # Страница 6: Экспорт
        self.export_report = ExportReportWidget()
        self.pages.addWidget(self.export_report)

        # Страница 7: История действий
        self.action_history = ActionHistoryWidget()
        self.pages.addWidget(self.action_history)

        content_layout.addWidget(self.pages, 1)
        main_splitter.addWidget(content_area)

        main_splitter.setStretchFactor(0, 0)
        main_splitter.setStretchFactor(1, 1)
        main_splitter.setSizes([220, 1100])

        main_layout.addWidget(main_splitter)

        # Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Готов к работе")

    def _connect_signals(self):
        self.server_list.server_selected.connect(self._on_server_selected)
        self.server_list.server_added.connect(self._refresh_all)
        self.server_list.server_deleted.connect(self._refresh_all)
        self.server_detail.refresh_requested.connect(self._refresh_all)
        self.network_scan.scan_finished.connect(self._refresh_all)
        self.network_map.server_selected.connect(self._on_map_server_selected)

    def _setup_tray(self):
        """Настроить иконку в системном трее."""
        icon_pix = _create_tray_icon_pixmap()
        self._tray_icon = QSystemTrayIcon(QIcon(icon_pix), self)

        tray_menu = QMenu()
        tray_menu.setStyleSheet("""
            QMenu { background-color: #2b2b2b; color: #e5e5e5; border: 1px solid #4a4a4a; }
            QMenu::item { padding: 6px 20px; }
            QMenu::item:selected { background-color: #0A84FF; }
        """)

        show_action = tray_menu.addAction("Показать окно")
        show_action.triggered.connect(self.show)
        show_action.triggered.connect(self.raise_)

        monitor_action = tray_menu.addAction("Вкл/Выкл мониторинг")
        monitor_action.triggered.connect(self._toggle_auto_monitor)

        tray_menu.addSeparator()

        quit_action = tray_menu.addAction("Выход")
        quit_action.triggered.connect(QApplication.quit)

        self._tray_icon.setContextMenu(tray_menu)
        self._tray_icon.setToolTip("Network Mapper — Мониторинг серверов")
        self._tray_icon.activated.connect(self._on_tray_activated)
        self._tray_icon.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.raise_()

    def _setup_auto_monitor(self):
        """Настроить таймер автоматического мониторинга."""
        self._monitor_timer = QTimer(self)
        self._monitor_timer.timeout.connect(self._run_monitor)
        self._monitor_enabled = False

    def _toggle_auto_monitor(self):
        self._monitor_enabled = not self._monitor_enabled
        if self._monitor_enabled:
            self.auto_monitor_btn.setText("  Авто-мониторинг: ВКЛ")
            self.auto_monitor_btn.setChecked(True)
            self.auto_monitor_btn.setStyleSheet(
                "color: #30D158; font-weight: bold;"
            )
            self.monitor_status_label.setText(
                f"  Интервал: {self._monitor_interval}с"
            )
            self._monitor_timer.start(self._monitor_interval * 1000)
            self._run_monitor()  # Сразу первый запуск
            self.status_bar.showMessage(
                f"Авто-мониторинг запущен (каждые {self._monitor_interval}с)"
            )
        else:
            self.auto_monitor_btn.setText("  Авто-мониторинг: ВЫКЛ")
            self.auto_monitor_btn.setChecked(False)
            self.auto_monitor_btn.setStyleSheet("")
            self.monitor_status_label.setText("  Остановлен")
            self._monitor_timer.stop()
            self.status_bar.showMessage("Авто-мониторинг остановлен")

    def _run_monitor(self):
        if self._monitor_worker and self._monitor_worker.isRunning():
            return

        self.monitor_status_label.setText("  Проверка серверов...")
        self._monitor_worker = AutoMonitorWorker()
        self._monitor_worker.status_changed.connect(self._on_status_changed)
        self._monitor_worker.all_finished.connect(self._on_monitor_finished)
        self._monitor_worker.start()

    def _on_status_changed(self, server_id, name, is_online):
        """Уведомление при смене статуса сервера."""
        if is_online:
            msg = f"✅ {name} — стал доступен"
        else:
            msg = f"❌ {name} — недоступен!"

        if self._tray_icon.isVisible():
            self._tray_icon.showMessage(
                "Network Mapper",
                msg,
                QSystemTrayIcon.MessageIcon.Information if is_online
                else QSystemTrayIcon.MessageIcon.Warning,
                5000
            )

        self.status_bar.showMessage(msg, 10000)

    def _on_monitor_finished(self, results):
        online = sum(1 for _, alive, _ in results if alive)
        total = len(results)
        self.monitor_status_label.setText(f"  Онлайн: {online}/{total}")
        self._refresh_all()

    def _show_page(self, page_key: str):
        for key, btn in self.nav_buttons.items():
            btn.setChecked(key == page_key)
            btn.setProperty("active", key == page_key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        page_map = {
            "dashboard": 0, "map": 1, "servers": 2, "scan": 3,
            "terminal": 4, "performance": 5, "export": 6, "history": 7,
        }
        idx = page_map.get(page_key, 0)
        self.pages.setCurrentIndex(idx)

        if page_key == "dashboard":
            self.dashboard.refresh()
        elif page_key == "map":
            self.network_map.refresh()
        elif page_key == "terminal":
            self.ssh_terminal.refresh()
        elif page_key == "performance":
            self.performance.refresh()
        elif page_key == "export":
            self.export_report.refresh()
        elif page_key == "history":
            self.action_history.refresh()

        titles = {
            "dashboard": "Обзор",
            "map": "Карта сети",
            "servers": "Управление серверами",
            "scan": "Сканирование сети",
            "terminal": "SSH-терминал",
            "performance": "Производительность",
            "export": "Экспорт отчётов",
            "history": "История действий",
        }
        self.status_bar.showMessage(titles.get(page_key, ""))

    def _on_server_selected(self, server: dict):
        self.server_detail.set_server(server)
        self.status_bar.showMessage(f"Сервер: {server['name']} ({server['ip_address']})")

    def _on_map_server_selected(self, server: dict):
        """При клике на сервер на карте — переключаемся на страницу серверов."""
        self._show_page("servers")
        self.server_detail.set_server(server)

    def _refresh_all(self, *args):
        self.server_list.refresh()
        self.dashboard.refresh()

    def closeEvent(self, event):
        """Сворачивать в трей при закрытии вместо выхода."""
        if self._tray_icon.isVisible():
            self.hide()
            self._tray_icon.showMessage(
                "Network Mapper",
                "Приложение свёрнуто в трей. Мониторинг продолжается.",
                QSystemTrayIcon.MessageIcon.Information,
                3000
            )
            event.ignore()
        else:
            event.accept()
