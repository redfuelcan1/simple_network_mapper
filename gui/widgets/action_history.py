"""
Виджет истории действий — подробная таблица всех операций.
Формат: Сервер | Команда | Результат | Статус | Дата
Фильтры: по серверу, по типу действия.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QSizePolicy, QMessageBox, QLineEdit, QAbstractItemView
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from db import database as db


# Читаемые названия типов действий
ACTION_TYPE_LABELS = {
    'ssh_command': 'SSH-команда',
    'ping': 'Пинг',
    'port_scan': 'Скан портов',
    'collect_info': 'Сбор информации',
    'network_scan': 'Скан сети',
    'server_add': 'Добавление сервера',
    'server_edit': 'Редактирование сервера',
    'server_delete': 'Удаление сервера',
}

STATUS_COLORS = {
    'success': '#30D158',
    'error': '#FF453A',
    'warning': '#FF9F0A',
}

STATUS_LABELS = {
    'success': 'Успешно',
    'error': 'Ошибка',
    'warning': 'Внимание',
}


class ActionHistoryWidget(QWidget):
    """Виджет подробной истории всех действий — адаптивный."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Заголовок
        title = QLabel("История действий")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #ffffff;")
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(title)

        # Панель фильтров
        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(10)

        # Фильтр по серверу
        filter_layout.addWidget(QLabel("Сервер:"))
        self.server_combo = QComboBox()
        self.server_combo.setMinimumWidth(180)
        self.server_combo.currentIndexChanged.connect(self._apply_filters)
        filter_layout.addWidget(self.server_combo)

        # Фильтр по типу действия
        filter_layout.addWidget(QLabel("Тип:"))
        self.type_combo = QComboBox()
        self.type_combo.setMinimumWidth(160)
        self.type_combo.currentIndexChanged.connect(self._apply_filters)
        filter_layout.addWidget(self.type_combo)

        # Фильтр по статусу
        filter_layout.addWidget(QLabel("Статус:"))
        self.status_combo = QComboBox()
        self.status_combo.addItem("Все", None)
        self.status_combo.addItem("Успешно", "success")
        self.status_combo.addItem("Ошибка", "error")
        self.status_combo.addItem("Внимание", "warning")
        self.status_combo.currentIndexChanged.connect(self._apply_filters)
        filter_layout.addWidget(self.status_combo)

        # Поиск
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по команде или результату...")
        self.search_edit.setMaximumWidth(300)
        self.search_edit.textChanged.connect(self._apply_text_filter)
        filter_layout.addWidget(self.search_edit)

        filter_layout.addStretch()

        # Кнопки
        refresh_btn = QPushButton("Обновить")
        refresh_btn.setObjectName("btnPrimary")
        refresh_btn.clicked.connect(self.refresh)
        filter_layout.addWidget(refresh_btn)

        clear_btn = QPushButton("Очистить историю")
        clear_btn.setObjectName("btnDanger")
        clear_btn.clicked.connect(self._clear_history)
        filter_layout.addWidget(clear_btn)

        layout.addLayout(filter_layout)

        # Счётчик записей
        self.count_label = QLabel("Записей: 0")
        self.count_label.setStyleSheet("color: #9a9a9a; font-size: 11px;")
        layout.addWidget(self.count_label)

        # Таблица истории — заполняет всё пространство
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Сервер", "IP", "Тип", "Команда", "Результат", "Дата"
        ])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setSortingEnabled(True)
        self.table.setWordWrap(True)
        self.table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.table, 1)

    def refresh(self):
        """Обновить фильтры и таблицу из БД."""
        self._update_filter_combos()
        self._apply_filters()

    def _update_filter_combos(self):
        """Обновить содержимое комбобоксов фильтров."""
        # Серверы
        current_srv = self.server_combo.currentData()
        self.server_combo.blockSignals(True)
        self.server_combo.clear()
        self.server_combo.addItem("Все серверы", None)
        for srv in db.get_all_servers():
            self.server_combo.addItem(f"{srv['name']} ({srv['ip_address']})", srv['id'])
        # Восстановить выбор
        for i in range(self.server_combo.count()):
            if self.server_combo.itemData(i) == current_srv:
                self.server_combo.setCurrentIndex(i)
                break
        self.server_combo.blockSignals(False)

        # Типы действий
        current_type = self.type_combo.currentData()
        self.type_combo.blockSignals(True)
        self.type_combo.clear()
        self.type_combo.addItem("Все типы", None)
        for at in db.get_action_types():
            label = ACTION_TYPE_LABELS.get(at, at)
            self.type_combo.addItem(label, at)
        for i in range(self.type_combo.count()):
            if self.type_combo.itemData(i) == current_type:
                self.type_combo.setCurrentIndex(i)
                break
        self.type_combo.blockSignals(False)

    def _apply_filters(self):
        """Загрузить данные с учётом фильтров."""
        server_id = self.server_combo.currentData()
        action_type = self.type_combo.currentData()

        actions = db.get_action_history(
            server_id=server_id,
            action_type=action_type,
            limit=2000
        )

        # Фильтр по статусу (в памяти, т.к. нет отдельного параметра в запросе)
        status_filter = self.status_combo.currentData()
        if status_filter:
            actions = [a for a in actions if a.get('status') == status_filter]

        self._populate_table(actions)

    def _apply_text_filter(self):
        """Фильтрация по тексту — скрывает строки таблицы."""
        text = self.search_edit.text().lower()
        visible = 0
        for row in range(self.table.rowCount()):
            match = False
            for col in [3, 4]:  # command, result
                item = self.table.item(row, col)
                if item and text in item.text().lower():
                    match = True
                    break
            # Также по серверу/IP
            for col in [0, 1]:
                item = self.table.item(row, col)
                if item and text in item.text().lower():
                    match = True
                    break
            self.table.setRowHidden(row, not match if text else False)
            if match or not text:
                visible += 1

        if text:
            self.count_label.setText(f"Показано: {visible} из {self.table.rowCount()}")

    def _populate_table(self, actions: list):
        """Заполнить таблицу данными."""
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(actions))

        for i, a in enumerate(actions):
            # Сервер
            srv_name = a.get('server_name', '—') or '—'
            name_item = QTableWidgetItem(srv_name)
            self.table.setItem(i, 0, name_item)

            # IP
            srv_ip = a.get('server_ip', '') or ''
            ip_item = QTableWidgetItem(srv_ip)
            ip_item.setForeground(QColor("#9a9a9a"))
            self.table.setItem(i, 1, ip_item)

            # Тип действия
            atype = a.get('action_type', '')
            type_label = ACTION_TYPE_LABELS.get(atype, atype)
            type_item = QTableWidgetItem(type_label)
            type_item.setForeground(QColor("#0A84FF"))
            self.table.setItem(i, 2, type_item)

            # Команда
            cmd = a.get('command', '')
            cmd_item = QTableWidgetItem(cmd)
            cmd_item.setToolTip(cmd)
            self.table.setItem(i, 3, cmd_item)

            # Результат (с цветом по статусу)
            result_text = a.get('result', '')
            result_item = QTableWidgetItem(result_text)
            result_item.setToolTip(result_text)
            status = a.get('status', 'success')
            color = STATUS_COLORS.get(status, '#e0e0e0')
            result_item.setForeground(QColor(color))
            self.table.setItem(i, 4, result_item)

            # Дата
            date_str = a.get('created_at', '')
            date_item = QTableWidgetItem(date_str)
            date_item.setForeground(QColor("#9a9a9a"))
            self.table.setItem(i, 5, date_item)

        self.table.setSortingEnabled(True)
        self.count_label.setText(f"Записей: {len(actions)}")

        # Применить текстовый фильтр если есть
        if self.search_edit.text():
            self._apply_text_filter()

    def _clear_history(self):
        """Очистить всю историю действий."""
        reply = QMessageBox.question(
            self, "Подтверждение",
            "Очистить всю историю действий?\nЭто действие необратимо.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            server_id = self.server_combo.currentData()
            db.clear_action_history(server_id=server_id)
            self.refresh()
