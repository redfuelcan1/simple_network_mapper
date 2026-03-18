"""
Виджет списка серверов — адаптивный, дерево заполняет всё пространство.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QPushButton, QLabel, QMenu, QLineEdit, QMessageBox, QSizePolicy
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QColor, QBrush, QIcon

from db import database as db
from gui.widgets.server_dialog import ServerDialog


class ServerListWidget(QWidget):
    """Виджет со списком серверов — адаптивный."""

    server_selected = Signal(dict)
    server_added = Signal()
    server_deleted = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Поиск
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск серверов...")
        self.search_edit.textChanged.connect(self._filter)
        layout.addWidget(self.search_edit)

        # Кнопка добавления
        add_btn = QPushButton("+ Добавить сервер")
        add_btn.setObjectName("btnPrimary")
        add_btn.clicked.connect(self._add_server)
        layout.addWidget(add_btn)

        # Дерево серверов — заполняет всё
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.tree, 1)

        # Счётчик
        self.count_label = QLabel("Серверов: 0")
        self.count_label.setStyleSheet("color: #9a9a9a; font-size: 11px;")
        self.count_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.count_label)

    def refresh(self):
        self.tree.clear()
        groups = db.get_servers_by_group()
        total = 0

        for group_name, servers in sorted(groups.items()):
            group_item = QTreeWidgetItem([f"  {group_name} ({len(servers)})"])
            group_item.setFlags(group_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            group_item.setForeground(0, QBrush(QColor("#0A84FF")))
            font = group_item.font(0)
            font.setBold(True)
            font.setPointSize(11)
            group_item.setFont(0, font)

            for srv in servers:
                total += 1
                last_scan = db.get_last_scan_result(srv['id'])
                is_alive = last_scan['is_alive'] if last_scan else None

                if is_alive is True:
                    status_icon = "● "
                    status_color = QColor("#30D158")
                elif is_alive is False:
                    status_icon = "● "
                    status_color = QColor("#FF453A")
                else:
                    status_icon = "○ "
                    status_color = QColor("#9a9a9a")

                display = f"{status_icon}{srv['name']}  ({srv['ip_address']})"
                child = QTreeWidgetItem([display])
                child.setData(0, Qt.ItemDataRole.UserRole, srv)
                child.setForeground(0, QBrush(status_color))
                group_item.addChild(child)

            self.tree.addTopLevelItem(group_item)

        self.tree.expandAll()
        self.count_label.setText(f"Серверов: {total}")

    def _filter(self, text: str):
        text = text.lower()
        for i in range(self.tree.topLevelItemCount()):
            group = self.tree.topLevelItem(i)
            visible_count = 0
            for j in range(group.childCount()):
                child = group.child(j)
                srv = child.data(0, Qt.ItemDataRole.UserRole)
                match = (text in srv['name'].lower() or
                         text in srv['ip_address'].lower() or
                         text in srv.get('description', '').lower())
                child.setHidden(not match)
                if match:
                    visible_count += 1
            group.setHidden(visible_count == 0)

    def _on_item_clicked(self, item: QTreeWidgetItem, col: int):
        srv = item.data(0, Qt.ItemDataRole.UserRole)
        if srv:
            self.server_selected.emit(srv)

    def _add_server(self):
        dialog = ServerDialog(self)
        if dialog.exec():
            data = dialog.get_data()
            try:
                new_id = db.add_server(**data)
                db.add_action(
                    server_id=new_id,
                    server_name=data['name'],
                    server_ip=data['ip_address'],
                    action_type='server_add',
                    command='Добавление сервера',
                    result=f"Создан сервер «{data['name']}» ({data['ip_address']}), "
                           f"группа: {data.get('group_name', '—')}",
                    status='success'
                )
                self.refresh()
                self.server_added.emit()
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось добавить сервер:\n{e}")

    def _context_menu(self, pos):
        item = self.tree.itemAt(pos)
        if not item:
            return
        srv = item.data(0, Qt.ItemDataRole.UserRole)
        if not srv:
            return

        menu = QMenu(self)
        edit_action = menu.addAction("Редактировать")
        ping_action = menu.addAction("Пинг")
        collect_action = menu.addAction("Собрать информацию")
        menu.addSeparator()
        delete_action = menu.addAction("Удалить")

        action = menu.exec(self.tree.viewport().mapToGlobal(pos))

        if action == edit_action:
            self._edit_server(srv)
        elif action == delete_action:
            self._delete_server(srv)
        elif action == ping_action:
            self.server_selected.emit(srv)
        elif action == collect_action:
            self.server_selected.emit(srv)

    def _edit_server(self, srv: dict):
        dialog = ServerDialog(self, server_data=srv)
        if dialog.exec():
            data = dialog.get_data()
            try:
                db.update_server(srv['id'], **data)
                db.add_action(
                    server_id=srv['id'],
                    server_name=data.get('name', srv['name']),
                    server_ip=data.get('ip_address', srv['ip_address']),
                    action_type='server_edit',
                    command='Редактирование сервера',
                    result=f"Обновлён сервер «{data.get('name', srv['name'])}»",
                    status='success'
                )
                self.refresh()
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось обновить сервер:\n{e}")

    def _delete_server(self, srv: dict):
        reply = QMessageBox.question(
            self, "Подтверждение",
            f"Удалить сервер «{srv['name']}» ({srv['ip_address']})?\n"
            "Все данные сервера будут удалены.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            db.add_action(
                server_id=None,
                server_name=srv['name'],
                server_ip=srv['ip_address'],
                action_type='server_delete',
                command='Удаление сервера',
                result=f"Удалён сервер «{srv['name']}» ({srv['ip_address']})",
                status='warning'
            )
            db.delete_server(srv['id'])
            self.refresh()
            self.server_deleted.emit(srv['id'])
