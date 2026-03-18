"""
Виджет подробной информации о сервере —
системная информация, диски, службы, логи.
Glassmorphism: парящие карточки информации, стеклянные вкладки.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QLabel, QFrame, QTextEdit, QPushButton,
    QComboBox, QProgressBar, QMessageBox, QGridLayout,
    QSizePolicy, QScrollArea
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor

from db import database as db
from gui.workers import ServerInfoWorker, PingWorker


class InfoRow(QFrame):
    """Строка с меткой и значением — стеклянный стиль."""
    def __init__(self, label: str, value: str = "—", parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            background-color: #323232;
            border: 1px solid #3d3d3d;
            border-radius: 6px;
        """)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)

        lbl = QLabel(label)
        lbl.setStyleSheet("color: #9a9a9a; font-size: 12px; min-width: 130px; background: transparent;")
        lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout.addWidget(lbl)

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet("color: #e5e5e5; font-size: 13px; font-weight: 500; background: transparent;")
        self.value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.value_label.setWordWrap(True)
        self.value_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(self.value_label, 1)

    def set_value(self, val: str):
        self.value_label.setText(val or "—")


class ServerDetailWidget(QWidget):
    """Панель подробной информации о выбранном сервере — адаптивная."""

    refresh_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_server = None
        self._worker = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(8)

        # Заголовок сервера
        header = QHBoxLayout()
        header.setSpacing(12)
        self.server_title = QLabel("Выберите сервер")
        self.server_title.setStyleSheet("font-size: 20px; font-weight: bold; color: #ffffff;")
        self.server_title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        header.addWidget(self.server_title)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("font-size: 13px; padding: 4px 12px; border-radius: 4px;")
        self.status_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        header.addWidget(self.status_label)

        layout.addLayout(header)

        # Прогресс-бар
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximumHeight(3)
        layout.addWidget(self.progress_bar)

        self.progress_label = QLabel("")
        self.progress_label.setStyleSheet("color: #9a9a9a; font-size: 11px;")
        self.progress_label.setVisible(False)
        layout.addWidget(self.progress_label)

        # Кнопки действий — компактные
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)
        self.collect_btn = QPushButton("Собрать информацию")
        self.collect_btn.setObjectName("btnPrimary")
        self.collect_btn.clicked.connect(self._collect_info)
        self.collect_btn.setEnabled(False)
        btn_layout.addWidget(self.collect_btn)

        self.ping_btn = QPushButton("Пинг")
        self.ping_btn.setObjectName("btnSuccess")
        self.ping_btn.clicked.connect(self._ping)
        self.ping_btn.setEnabled(False)
        btn_layout.addWidget(self.ping_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # Вкладки — забирают всё оставшееся пространство
        self.tabs = QTabWidget()
        self.tabs.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.tabs, 1)

        # === Вкладка: Система (двухколоночная сетка) ===
        self.system_tab = QWidget()
        sys_scroll = QScrollArea()
        sys_scroll.setWidget(self.system_tab)
        sys_scroll.setWidgetResizable(True)
        sys_scroll.setFrameShape(QFrame.Shape.NoFrame)
        sys_scroll.setStyleSheet("background: transparent;")

        sys_grid = QGridLayout(self.system_tab)
        sys_grid.setSpacing(6)
        sys_grid.setContentsMargins(8, 8, 8, 8)

        self.info_hostname = InfoRow("Hostname:")
        self.info_os = InfoRow("ОС:")
        self.info_kernel = InfoRow("Ядро:")
        self.info_arch = InfoRow("Архитектура:")
        self.info_cpu = InfoRow("CPU:")
        self.info_cores = InfoRow("Ядер CPU:")
        self.info_ram = InfoRow("RAM:")
        self.info_uptime = InfoRow("Uptime:")
        self.info_load = InfoRow("Load Average:")

        rows = [
            self.info_hostname, self.info_os,
            self.info_kernel, self.info_arch,
            self.info_cpu, self.info_cores,
            self.info_ram, self.info_uptime,
            self.info_load,
        ]
        for i, widget in enumerate(rows):
            row = i // 2
            col = i % 2
            sys_grid.addWidget(widget, row, col)

        # Вертикальный stretch внизу для прижатия к верху при малом количестве данных
        sys_grid.setRowStretch(len(rows) // 2 + 1, 1)

        self.tabs.addTab(sys_scroll, "Система")

        # === Вкладка: Диски — таблица на всё пространство ===
        self.disks_tab = QWidget()
        disks_layout = QVBoxLayout(self.disks_tab)
        disks_layout.setContentsMargins(4, 4, 4, 4)

        self.disks_table = QTableWidget()
        self.disks_table.setColumnCount(7)
        self.disks_table.setHorizontalHeaderLabels([
            "Устройство", "Точка монтирования", "ФС", "Всего (ГБ)",
            "Использовано (ГБ)", "Свободно (ГБ)", "Использование %"
        ])
        self.disks_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.disks_table.setAlternatingRowColors(True)
        self.disks_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.disks_table.verticalHeader().setVisible(False)
        self.disks_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        disks_layout.addWidget(self.disks_table)

        self.tabs.addTab(self.disks_tab, "Диски")

        # === Вкладка: Службы — таблица на всё пространство ===
        self.services_tab = QWidget()
        svc_layout = QVBoxLayout(self.services_tab)
        svc_layout.setContentsMargins(4, 4, 4, 4)

        self.services_table = QTableWidget()
        self.services_table.setColumnCount(5)
        self.services_table.setHorizontalHeaderLabels([
            "Название", "Порт", "Протокол", "Статус", "Описание"
        ])
        self.services_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.services_table.setAlternatingRowColors(True)
        self.services_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.services_table.setSortingEnabled(True)
        self.services_table.verticalHeader().setVisible(False)
        self.services_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        svc_layout.addWidget(self.services_table)

        self.tabs.addTab(self.services_tab, "Службы и порты")

        # === Вкладка: SMB-шары ===
        self.smb_tab = QWidget()
        smb_layout = QVBoxLayout(self.smb_tab)
        smb_layout.setContentsMargins(4, 4, 4, 4)

        self.smb_table = QTableWidget()
        self.smb_table.setColumnCount(5)
        self.smb_table.setHorizontalHeaderLabels([
            "Имя шары", "Путь", "Только чтение", "Гостевой доступ", "Подключений"
        ])
        self.smb_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.smb_table.setAlternatingRowColors(True)
        self.smb_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.smb_table.verticalHeader().setVisible(False)
        self.smb_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        smb_layout.addWidget(self.smb_table)

        self.smb_empty_label = QLabel("SMB-шары не обнаружены. Samba может быть не установлена.")
        self.smb_empty_label.setStyleSheet("color: #9a9a9a; font-size: 12px; padding: 20px;")
        self.smb_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.smb_empty_label.setVisible(False)
        smb_layout.addWidget(self.smb_empty_label)

        self.tabs.addTab(self.smb_tab, "SMB-шары")

        # === Вкладка: Пользователи ===
        self.users_tab = QWidget()
        users_layout = QVBoxLayout(self.users_tab)
        users_layout.setContentsMargins(4, 4, 4, 4)

        self.users_table = QTableWidget()
        self.users_table.setColumnCount(6)
        self.users_table.setHorizontalHeaderLabels([
            "Пользователь", "Терминал", "Тип сессии", "Удалённый хост", "Время входа", "Простой"
        ])
        self.users_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.users_table.setAlternatingRowColors(True)
        self.users_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.users_table.verticalHeader().setVisible(False)
        self.users_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        users_layout.addWidget(self.users_table)

        self.users_empty_label = QLabel("Нет активных пользовательских сессий.")
        self.users_empty_label.setStyleSheet("color: #9a9a9a; font-size: 12px; padding: 20px;")
        self.users_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.users_empty_label.setVisible(False)
        users_layout.addWidget(self.users_empty_label)

        self.tabs.addTab(self.users_tab, "Пользователи")

        # === Вкладка: Docker ===
        self.docker_tab = QWidget()
        docker_layout = QVBoxLayout(self.docker_tab)
        docker_layout.setContentsMargins(4, 4, 4, 4)
        docker_layout.setSpacing(4)

        docker_lbl = QLabel("Контейнеры")
        docker_lbl.setStyleSheet("color: #9a9a9a; font-size: 11px; font-weight: bold;")
        docker_layout.addWidget(docker_lbl)

        self.docker_table = QTableWidget()
        self.docker_table.setColumnCount(7)
        self.docker_table.setHorizontalHeaderLabels([
            "Имя", "Образ", "Статус", "CPU", "RAM", "Порты", "Сеть I/O"
        ])
        self.docker_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.docker_table.setAlternatingRowColors(True)
        self.docker_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.docker_table.verticalHeader().setVisible(False)
        self.docker_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        docker_layout.addWidget(self.docker_table, 1)

        docker_img_lbl = QLabel("Образы")
        docker_img_lbl.setStyleSheet("color: #9a9a9a; font-size: 11px; font-weight: bold;")
        docker_layout.addWidget(docker_img_lbl)

        self.docker_images_table = QTableWidget()
        self.docker_images_table.setColumnCount(4)
        self.docker_images_table.setHorizontalHeaderLabels([
            "Репозиторий:Тег", "ID", "Размер", "Создан"
        ])
        self.docker_images_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.docker_images_table.setAlternatingRowColors(True)
        self.docker_images_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.docker_images_table.verticalHeader().setVisible(False)
        self.docker_images_table.setMaximumHeight(200)
        docker_layout.addWidget(self.docker_images_table)

        self.docker_empty_label = QLabel("Docker не обнаружен или нет контейнеров.")
        self.docker_empty_label.setStyleSheet("color: #9a9a9a; font-size: 12px; padding: 20px;")
        self.docker_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.docker_empty_label.setVisible(False)
        docker_layout.addWidget(self.docker_empty_label)

        self.tabs.addTab(self.docker_tab, "Docker")

        # === Вкладка: Конфигурации ===
        self.configs_tab = QWidget()
        configs_layout = QVBoxLayout(self.configs_tab)
        configs_layout.setContentsMargins(4, 4, 4, 4)
        configs_layout.setSpacing(4)

        configs_header = QHBoxLayout()
        cfg_lbl = QLabel("Файл:")
        cfg_lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        configs_header.addWidget(cfg_lbl)

        self.config_combo = QComboBox()
        self.config_combo.setMinimumWidth(300)
        self.config_combo.currentIndexChanged.connect(self._on_config_selected)
        configs_header.addWidget(self.config_combo)

        self.config_version_label = QLabel("")
        self.config_version_label.setStyleSheet("color: #9a9a9a; font-size: 11px;")
        configs_header.addWidget(self.config_version_label)
        configs_header.addStretch()
        configs_layout.addLayout(configs_header)

        self.config_text = QTextEdit()
        self.config_text.setReadOnly(True)
        self.config_text.setStyleSheet("""
            QTextEdit {
                font-family: 'SF Mono', 'JetBrains Mono', 'Fira Code', monospace;
                font-size: 12px;
                background-color: #1a1a1a;
                color: #00ff41;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                padding: 6px;
            }
        """)
        self.config_text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        configs_layout.addWidget(self.config_text, 1)

        self.configs_empty_label = QLabel("Конфигурации не собраны. Нажмите «Собрать информацию».")
        self.configs_empty_label.setStyleSheet("color: #9a9a9a; font-size: 12px; padding: 20px;")
        self.configs_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.configs_empty_label.setVisible(False)
        configs_layout.addWidget(self.configs_empty_label)

        self.tabs.addTab(self.configs_tab, "Конфиги")

        # === Вкладка: Логи — заполняет всё ===
        self.logs_tab = QWidget()
        logs_layout = QVBoxLayout(self.logs_tab)
        logs_layout.setContentsMargins(4, 4, 4, 4)
        logs_layout.setSpacing(6)

        log_filter_layout = QHBoxLayout()
        log_filter_layout.setSpacing(8)
        log_lbl = QLabel("Источник:")
        log_lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        log_filter_layout.addWidget(log_lbl)
        self.log_source_combo = QComboBox()
        self.log_source_combo.addItems(["Все", "journal", "syslog", "dmesg", "auth", "nginx", "apache"])
        self.log_source_combo.setMaximumWidth(200)
        self.log_source_combo.currentTextChanged.connect(self._filter_logs)
        log_filter_layout.addWidget(self.log_source_combo)
        log_filter_layout.addStretch()
        logs_layout.addLayout(log_filter_layout)

        self.logs_text = QTextEdit()
        self.logs_text.setReadOnly(True)
        self.logs_text.setStyleSheet("""
            QTextEdit {
                font-family: 'SF Mono', 'JetBrains Mono', 'Fira Code', monospace;
                font-size: 12px;
                background-color: #1e1e1e;
                color: #e5e5e5;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                padding: 6px;
            }
        """)
        self.logs_text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        logs_layout.addWidget(self.logs_text, 1)

        self.tabs.addTab(self.logs_tab, "Логи")

    def set_server(self, server: dict):
        """Установить текущий сервер и загрузить данные из БД."""
        self.current_server = server
        self.server_title.setText(f"{server['name']}  ({server['ip_address']})")
        self.collect_btn.setEnabled(True)
        self.ping_btn.setEnabled(True)

        last_scan = db.get_last_scan_result(server['id'])
        if last_scan and last_scan['is_alive']:
            self.status_label.setText("● Онлайн")
            self.status_label.setStyleSheet(
                "color: #30D158; font-size: 13px; background-color: #1a2e1a; "
                "padding: 4px 12px; border-radius: 4px;"
            )
        elif last_scan:
            self.status_label.setText("● Оффлайн")
            self.status_label.setStyleSheet(
                "color: #FF453A; font-size: 13px; background-color: #2e1a1a; "
                "padding: 4px 12px; border-radius: 4px;"
            )
        else:
            self.status_label.setText("○ Неизвестно")
            self.status_label.setStyleSheet(
                "color: #9a9a9a; font-size: 13px; background-color: #2b2b2b; "
                "padding: 4px 12px; border-radius: 4px;"
            )

        self._load_system_info()
        self._load_disks()
        self._load_services()
        self._load_smb_shares()
        self._load_connected_users()
        self._load_docker()
        self._load_configs()
        self._load_logs()

    def _load_system_info(self):
        if not self.current_server:
            return
        info = db.get_latest_system_info(self.current_server['id'])
        if info:
            self.info_hostname.set_value(info.get('hostname'))
            self.info_os.set_value(f"{info.get('os_name', '')} {info.get('os_version', '')}")
            self.info_kernel.set_value(info.get('kernel_version'))
            self.info_arch.set_value(info.get('architecture'))
            self.info_cpu.set_value(info.get('cpu_model'))
            self.info_cores.set_value(str(info.get('cpu_cores', '—')))
            ram_total = info.get('ram_total_mb')
            ram_used = info.get('ram_used_mb')
            if ram_total and ram_used:
                pct = round(ram_used / ram_total * 100, 1)
                self.info_ram.set_value(f"{ram_used} МБ / {ram_total} МБ ({pct}%)")
            else:
                self.info_ram.set_value("—")
            self.info_uptime.set_value(info.get('uptime'))
            self.info_load.set_value(info.get('load_average'))
        else:
            for w in [self.info_hostname, self.info_os, self.info_kernel,
                      self.info_arch, self.info_cpu, self.info_cores,
                      self.info_ram, self.info_uptime, self.info_load]:
                w.set_value("—")

    def _load_disks(self):
        if not self.current_server:
            return
        disks = db.get_disk_info(self.current_server['id'])
        self.disks_table.setRowCount(len(disks))
        for i, d in enumerate(disks):
            self.disks_table.setItem(i, 0, QTableWidgetItem(d.get('device', '')))
            self.disks_table.setItem(i, 1, QTableWidgetItem(d.get('mount_point', '')))
            self.disks_table.setItem(i, 2, QTableWidgetItem(d.get('filesystem', '')))
            self.disks_table.setItem(i, 3, QTableWidgetItem(f"{d.get('total_gb', 0):.1f}"))
            self.disks_table.setItem(i, 4, QTableWidgetItem(f"{d.get('used_gb', 0):.1f}"))
            self.disks_table.setItem(i, 5, QTableWidgetItem(f"{d.get('available_gb', 0):.1f}"))
            pct = d.get('use_percent', 0)
            pct_item = QTableWidgetItem(f"{pct:.0f}%")
            if pct > 90:
                pct_item.setForeground(QColor("#FF453A"))
            elif pct > 75:
                pct_item.setForeground(QColor("#FF9F0A"))
            else:
                pct_item.setForeground(QColor("#30D158"))
            self.disks_table.setItem(i, 6, pct_item)

    def _load_services(self):
        if not self.current_server:
            return
        services = db.get_services(self.current_server['id'])
        self.services_table.setRowCount(len(services))
        for i, svc in enumerate(services):
            self.services_table.setItem(i, 0, QTableWidgetItem(svc.get('service_name', '')))
            port_val = str(svc.get('port', '')) if svc.get('port') else '—'
            self.services_table.setItem(i, 1, QTableWidgetItem(port_val))
            self.services_table.setItem(i, 2, QTableWidgetItem(svc.get('protocol', '')))
            status = svc.get('status', 'unknown')
            status_item = QTableWidgetItem(status)
            if status in ('running', 'listening'):
                status_item.setForeground(QColor("#30D158"))
            elif status == 'stopped':
                status_item.setForeground(QColor("#FF453A"))
            else:
                status_item.setForeground(QColor("#9a9a9a"))
            self.services_table.setItem(i, 3, status_item)
            self.services_table.setItem(i, 4, QTableWidgetItem(svc.get('description', '')))

    def _load_smb_shares(self):
        if not self.current_server:
            return
        shares = db.get_smb_shares(self.current_server['id'])
        self.smb_table.setRowCount(len(shares))
        self.smb_empty_label.setVisible(len(shares) == 0)
        self.smb_table.setVisible(len(shares) > 0)
        for i, s in enumerate(shares):
            self.smb_table.setItem(i, 0, QTableWidgetItem(s.get('share_name', '')))
            self.smb_table.setItem(i, 1, QTableWidgetItem(s.get('path', '')))

            ro_val = s.get('read_only')
            ro_text = 'Да' if ro_val == 1 else ('Нет' if ro_val == 0 else '—')
            ro_item = QTableWidgetItem(ro_text)
            if ro_val == 1:
                ro_item.setForeground(QColor("#FF9F0A"))
            elif ro_val == 0:
                ro_item.setForeground(QColor("#30D158"))
            self.smb_table.setItem(i, 2, ro_item)

            go_val = s.get('guest_ok')
            go_text = 'Да' if go_val == 1 else ('Нет' if go_val == 0 else '—')
            go_item = QTableWidgetItem(go_text)
            if go_val == 1:
                go_item.setForeground(QColor("#FF9F0A"))
            elif go_val == 0:
                go_item.setForeground(QColor("#30D158"))
            self.smb_table.setItem(i, 3, go_item)

            conn_count = s.get('active_connections', 0)
            conn_item = QTableWidgetItem(str(conn_count))
            if conn_count > 0:
                conn_item.setForeground(QColor("#0A84FF"))
            else:
                conn_item.setForeground(QColor("#9a9a9a"))
            self.smb_table.setItem(i, 4, conn_item)

    def _load_docker(self):
        if not self.current_server:
            return
        containers = db.get_docker_containers(self.current_server['id'])
        images = db.get_docker_images(self.current_server['id'])

        has_data = len(containers) > 0 or len(images) > 0
        self.docker_table.setVisible(has_data)
        self.docker_images_table.setVisible(has_data)
        self.docker_empty_label.setVisible(not has_data)

        self.docker_table.setRowCount(len(containers))
        for i, c in enumerate(containers):
            self.docker_table.setItem(i, 0, QTableWidgetItem(c.get('name', '')))
            self.docker_table.setItem(i, 1, QTableWidgetItem(c.get('image', '')))

            status = c.get('status', '')
            status_item = QTableWidgetItem(status)
            if c.get('is_running'):
                status_item.setForeground(QColor("#30D158"))
            else:
                status_item.setForeground(QColor("#FF453A"))
            self.docker_table.setItem(i, 2, status_item)

            cpu = c.get('cpu_percent', '')
            cpu_item = QTableWidgetItem(cpu)
            if cpu and cpu.replace('%', '').replace('.', '').isdigit():
                val = float(cpu.replace('%', ''))
                if val > 80:
                    cpu_item.setForeground(QColor("#FF453A"))
                elif val > 50:
                    cpu_item.setForeground(QColor("#FF9F0A"))
                else:
                    cpu_item.setForeground(QColor("#30D158"))
            self.docker_table.setItem(i, 3, cpu_item)

            self.docker_table.setItem(i, 4, QTableWidgetItem(c.get('mem_usage', '')))
            self.docker_table.setItem(i, 5, QTableWidgetItem(c.get('ports', '')))
            self.docker_table.setItem(i, 6, QTableWidgetItem(c.get('net_io', '')))

        self.docker_images_table.setRowCount(len(images))
        for i, img in enumerate(images):
            self.docker_images_table.setItem(i, 0, QTableWidgetItem(img.get('repository_tag', '')))
            self.docker_images_table.setItem(i, 1, QTableWidgetItem(img.get('image_id', '')))
            self.docker_images_table.setItem(i, 2, QTableWidgetItem(img.get('size', '')))
            self.docker_images_table.setItem(i, 3, QTableWidgetItem(img.get('created', '')))

    def _load_configs(self):
        if not self.current_server:
            return
        configs = db.get_config_backups(self.current_server['id'], latest_only=True)
        self._configs_data = configs

        self.config_combo.blockSignals(True)
        self.config_combo.clear()

        has_data = len(configs) > 0
        self.config_combo.setVisible(has_data)
        self.config_text.setVisible(has_data)
        self.configs_empty_label.setVisible(not has_data)

        for cfg in configs:
            self.config_combo.addItem(
                f"{cfg['description']} ({cfg['path']}) v{cfg['version']}",
                cfg['id']
            )
        self.config_combo.blockSignals(False)

        if configs:
            self._on_config_selected(0)

    def _on_config_selected(self, index):
        if not hasattr(self, '_configs_data') or index < 0:
            return
        if index < len(self._configs_data):
            cfg = self._configs_data[index]
            self.config_text.setPlainText(cfg.get('content', ''))
            self.config_version_label.setText(
                f"Версия {cfg['version']} | {cfg.get('size_bytes', 0)} байт | "
                f"{cfg.get('collected_at', '')}"
            )

    def _load_connected_users(self):
        if not self.current_server:
            return
        users = db.get_connected_users(self.current_server['id'])
        self.users_table.setRowCount(len(users))
        self.users_empty_label.setVisible(len(users) == 0)
        self.users_table.setVisible(len(users) > 0)

        session_colors = {
            'ssh': '#0A84FF',
            'console': '#30D158',
            'smb': '#FF9F0A',
        }

        for i, u in enumerate(users):
            self.users_table.setItem(i, 0, QTableWidgetItem(u.get('username', '')))
            self.users_table.setItem(i, 1, QTableWidgetItem(u.get('terminal', '')))

            stype = u.get('session_type', 'ssh')
            stype_item = QTableWidgetItem(stype.upper())
            color = session_colors.get(stype, '#9a9a9a')
            stype_item.setForeground(QColor(color))
            self.users_table.setItem(i, 2, stype_item)

            self.users_table.setItem(i, 3, QTableWidgetItem(u.get('remote_host', '')))
            self.users_table.setItem(i, 4, QTableWidgetItem(u.get('login_time', '')))
            self.users_table.setItem(i, 5, QTableWidgetItem(u.get('idle', '')))

    def _load_logs(self):
        if not self.current_server:
            return
        source_filter = self.log_source_combo.currentText()
        source = None if source_filter == "Все" else source_filter
        logs = db.get_logs(self.current_server['id'], limit=300, log_source=source)

        self.logs_text.clear()
        color_map = {
            'error': '#FF453A',
            'warning': '#FF9F0A',
            'info': '#c9d1d9',
            'debug': '#9a9a9a',
        }
        lines = []
        for log in logs:
            color = color_map.get(log.get('log_level', 'info'), '#c9d1d9')
            msg = log.get('message', '').replace('<', '&lt;').replace('>', '&gt;')
            lines.append(f'<span style="color: {color}">{msg}</span>')

        if lines:
            self.logs_text.setHtml('<br>'.join(lines))
        else:
            self.logs_text.setPlainText("Логи пока не собраны. Нажмите «Собрать информацию».")

    def _filter_logs(self):
        self._load_logs()

    def _collect_info(self):
        if not self.current_server:
            return
        self.collect_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_label.setVisible(True)
        self._worker = ServerInfoWorker(self.current_server)
        self._worker.progress_msg.connect(self._on_progress)
        self._worker.finished.connect(self._on_collect_finished)
        self._worker.error.connect(self._on_collect_error)
        self._worker.start()

    def _on_progress(self, msg: str):
        self.progress_label.setText(msg)

    def _on_collect_finished(self, result: dict):
        self.progress_bar.setVisible(False)
        self.progress_label.setVisible(False)
        self.collect_btn.setEnabled(True)
        self._load_system_info()
        self._load_disks()
        self._load_services()
        self._load_smb_shares()
        self._load_connected_users()
        self._load_docker()
        self._load_configs()
        self._load_logs()
        self.status_label.setText("● Онлайн")
        self.status_label.setStyleSheet(
            "color: #30D158; font-size: 13px; background-color: #1a2e1a; "
            "padding: 4px 12px; border-radius: 4px;"
        )
        self.refresh_requested.emit()

    def _on_collect_error(self, error_msg: str):
        self.progress_bar.setVisible(False)
        self.progress_label.setVisible(False)
        self.collect_btn.setEnabled(True)
        QMessageBox.warning(self, "Ошибка сбора данных", error_msg)

    def _ping(self):
        if not self.current_server:
            return
        self.ping_btn.setEnabled(False)
        self._ping_worker = PingWorker(
            self.current_server['ip_address'],
            server_id=self.current_server['id'],
            server_name=self.current_server['name']
        )
        self._ping_worker.finished.connect(self._on_ping_finished)
        self._ping_worker.start()

    def _on_ping_finished(self, ip, alive, response_time):
        self.ping_btn.setEnabled(True)
        if self.current_server:
            db.add_scan_result(self.current_server['id'], alive, response_time)
        if alive:
            self.status_label.setText(f"● Онлайн ({response_time} мс)")
            self.status_label.setStyleSheet(
                "color: #30D158; font-size: 13px; background-color: #1a2e1a; "
                "padding: 4px 12px; border-radius: 4px;"
            )
        else:
            self.status_label.setText("● Оффлайн")
            self.status_label.setStyleSheet(
                "color: #FF453A; font-size: 13px; background-color: #2e1a1a; "
                "padding: 4px 12px; border-radius: 4px;"
            )
        self.refresh_requested.emit()
