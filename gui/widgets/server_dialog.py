"""
Диалог добавления / редактирования сервера.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QSpinBox, QComboBox, QTextEdit,
    QPushButton, QLabel, QFileDialog, QMessageBox
)
from PySide6.QtCore import Qt


class ServerDialog(QDialog):
    """Диалог для добавления или редактирования сервера."""

    def __init__(self, parent=None, server_data: dict = None):
        super().__init__(parent)
        self.server_data = server_data
        self.result_data = None

        is_edit = server_data is not None
        self.setWindowTitle("Редактирование сервера" if is_edit else "Добавление сервера")
        self.setMinimumWidth(480)
        self._build_ui()

        if is_edit:
            self._fill_data(server_data)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(8)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Название
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Например: Web Server 1")
        form.addRow("Название:", self.name_edit)

        # IP-адрес
        self.ip_edit = QLineEdit()
        self.ip_edit.setPlaceholderText("192.168.1.100")
        form.addRow("IP-адрес:", self.ip_edit)

        # SSH порт
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(22)
        form.addRow("SSH порт:", self.port_spin)

        # Пользователь SSH
        self.user_edit = QLineEdit()
        self.user_edit.setText("root")
        form.addRow("SSH пользователь:", self.user_edit)

        # Пароль
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Пароль (или используйте SSH-ключ)")
        form.addRow("Пароль:", self.password_edit)

        # SSH ключ
        key_layout = QHBoxLayout()
        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("Путь к SSH-ключу")
        key_layout.addWidget(self.key_edit)
        browse_btn = QPushButton("Обзор")
        browse_btn.setMaximumWidth(80)
        browse_btn.clicked.connect(self._browse_key)
        key_layout.addWidget(browse_btn)
        form.addRow("SSH ключ:", key_layout)

        # Группа
        self.group_combo = QComboBox()
        self.group_combo.setEditable(True)
        self.group_combo.addItems([
            "Без группы", "Продакшен", "Стейджинг", "Разработка",
            "Базы данных", "Веб-серверы", "Мониторинг"
        ])
        form.addRow("Группа:", self.group_combo)

        # Описание
        self.desc_edit = QTextEdit()
        self.desc_edit.setMaximumHeight(80)
        self.desc_edit.setPlaceholderText("Краткое описание сервера...")
        form.addRow("Описание:", self.desc_edit)

        layout.addLayout(form)

        # Кнопки
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Сохранить")
        save_btn.setObjectName("btnPrimary")
        save_btn.clicked.connect(self._save)
        btn_layout.addWidget(save_btn)

        layout.addLayout(btn_layout)

    def _browse_key(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбрать SSH ключ", "", "Все файлы (*)"
        )
        if path:
            self.key_edit.setText(path)

    def _fill_data(self, data: dict):
        self.name_edit.setText(data.get('name', ''))
        self.ip_edit.setText(data.get('ip_address', ''))
        self.port_spin.setValue(data.get('ssh_port', 22))
        self.user_edit.setText(data.get('ssh_user', 'root'))
        self.password_edit.setText(data.get('ssh_password', ''))
        self.key_edit.setText(data.get('ssh_key_path', ''))
        self.desc_edit.setText(data.get('description', ''))

        group = data.get('group_name', 'Без группы')
        idx = self.group_combo.findText(group)
        if idx >= 0:
            self.group_combo.setCurrentIndex(idx)
        else:
            self.group_combo.setCurrentText(group)

    def _save(self):
        name = self.name_edit.text().strip()
        ip = self.ip_edit.text().strip()

        if not name:
            QMessageBox.warning(self, "Ошибка", "Укажите название сервера")
            return
        if not ip:
            QMessageBox.warning(self, "Ошибка", "Укажите IP-адрес")
            return

        self.result_data = {
            'name': name,
            'ip_address': ip,
            'ssh_port': self.port_spin.value(),
            'ssh_user': self.user_edit.text().strip() or 'root',
            'ssh_password': self.password_edit.text(),
            'ssh_key_path': self.key_edit.text().strip(),
            'group_name': self.group_combo.currentText().strip() or 'Без группы',
            'description': self.desc_edit.toPlainText().strip(),
        }
        self.accept()

    def get_data(self) -> dict:
        return self.result_data
