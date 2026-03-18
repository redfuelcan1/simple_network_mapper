"""
Встроенный SSH-терминал — выполнение произвольных команд на сервере.
macOS Dark Mode стиль.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTextEdit, QLineEdit, QPushButton, QComboBox,
    QSizePolicy, QFrame, QSplitter
)
from PySide6.QtCore import Qt, Signal, QThread, QObject
from PySide6.QtGui import QFont, QColor, QTextCursor

from core.ssh_collector import SSHCollector
from db import database as db


class SSHCommandWorker(QThread):
    """Выполнение SSH-команды в фоне."""
    output_ready = Signal(str, str)  # stdout, status
    error = Signal(str)

    def __init__(self, collector, command, parent=None):
        super().__init__(parent)
        self.collector = collector
        self.command = command

    def run(self):
        try:
            if not self.collector._client:
                self.error.emit("SSH-соединение не установлено")
                return
            _, stdout, stderr = self.collector._client.exec_command(
                self.command, timeout=30
            )
            out = stdout.read().decode('utf-8', errors='replace')
            err = stderr.read().decode('utf-8', errors='replace')

            if err and not out:
                self.output_ready.emit(err, 'error')
            elif err:
                self.output_ready.emit(out + '\n' + err, 'warning')
            else:
                self.output_ready.emit(out, 'success')
        except Exception as e:
            self.error.emit(str(e))


class SSHConnectWorker(QThread):
    """Подключение по SSH в фоне."""
    connected = Signal(object)  # SSHCollector
    error = Signal(str)

    def __init__(self, server, parent=None):
        super().__init__(parent)
        self.server = server

    def run(self):
        try:
            collector = SSHCollector(
                host=self.server['ip_address'],
                port=self.server.get('ssh_port', 22),
                username=self.server.get('ssh_user', 'root'),
                password=self.server.get('ssh_password', ''),
                key_path=self.server.get('ssh_key_path', ''),
            )
            collector.connect()
            self.connected.emit(collector)
        except Exception as e:
            self.error.emit(str(e))


class SSHTerminalWidget(QWidget):
    """Встроенный SSH-терминал с историей команд."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._collector = None
        self._current_server = None
        self._cmd_worker = None
        self._connect_worker = None
        self._command_history = []
        self._history_index = -1
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(8)

        # Заголовок
        header = QHBoxLayout()
        title = QLabel("SSH-терминал")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #ffffff;")
        header.addWidget(title)

        self.status_label = QLabel("● Отключено")
        self.status_label.setStyleSheet(
            "color: #FF453A; font-size: 13px; padding: 4px 12px; "
            "background-color: #2e1a1a; border-radius: 4px;"
        )
        header.addWidget(self.status_label)
        header.addStretch()
        layout.addLayout(header)

        # Выбор сервера и подключение
        connect_layout = QHBoxLayout()
        connect_layout.setSpacing(8)

        lbl = QLabel("Сервер:")
        lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        connect_layout.addWidget(lbl)

        self.server_combo = QComboBox()
        self.server_combo.setMinimumWidth(200)
        self.server_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        connect_layout.addWidget(self.server_combo)

        self.connect_btn = QPushButton("Подключиться")
        self.connect_btn.setObjectName("btnPrimary")
        self.connect_btn.clicked.connect(self._toggle_connection)
        connect_layout.addWidget(self.connect_btn)

        self.disconnect_btn = QPushButton("Отключиться")
        self.disconnect_btn.setObjectName("btnDanger")
        self.disconnect_btn.setVisible(False)
        self.disconnect_btn.clicked.connect(self._disconnect)
        connect_layout.addWidget(self.disconnect_btn)

        connect_layout.addStretch()
        layout.addLayout(connect_layout)

        # Терминальный вывод
        self.terminal_output = QTextEdit()
        self.terminal_output.setReadOnly(True)
        self.terminal_output.setFont(QFont("SF Mono, JetBrains Mono, Fira Code, monospace", 12))
        self.terminal_output.setStyleSheet("""
            QTextEdit {
                background-color: #1a1a1a;
                color: #00ff41;
                border: 1px solid #3d3d3d;
                border-radius: 8px;
                padding: 8px;
                font-family: 'SF Mono', 'JetBrains Mono', 'Fira Code', monospace;
                font-size: 12px;
            }
        """)
        self.terminal_output.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.terminal_output, 1)

        # Строка ввода команды
        input_layout = QHBoxLayout()
        input_layout.setSpacing(6)

        self.prompt_label = QLabel("$")
        self.prompt_label.setStyleSheet(
            "color: #0A84FF; font-size: 14px; font-weight: bold; font-family: monospace;"
        )
        input_layout.addWidget(self.prompt_label)

        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Введите команду...")
        self.cmd_input.setFont(QFont("SF Mono, JetBrains Mono, Fira Code, monospace", 13))
        self.cmd_input.setStyleSheet("""
            QLineEdit {
                background-color: #2a2a2a;
                color: #e5e5e5;
                border: 1px solid #3d3d3d;
                border-radius: 6px;
                padding: 8px 12px;
                font-family: 'SF Mono', 'JetBrains Mono', 'Fira Code', monospace;
                font-size: 13px;
            }
            QLineEdit:focus {
                border-color: #0A84FF;
            }
        """)
        self.cmd_input.returnPressed.connect(self._execute_command)
        self.cmd_input.setEnabled(False)
        input_layout.addWidget(self.cmd_input, 1)

        self.exec_btn = QPushButton("Выполнить")
        self.exec_btn.setObjectName("btnSuccess")
        self.exec_btn.clicked.connect(self._execute_command)
        self.exec_btn.setEnabled(False)
        input_layout.addWidget(self.exec_btn)

        # Быстрые команды
        self.quick_combo = QComboBox()
        self.quick_combo.addItems([
            "Быстрые команды",
            "top -bn1 | head -20",
            "df -h",
            "free -h",
            "uptime",
            "docker ps",
            "systemctl list-units --failed",
            "journalctl -n 50 --no-pager",
            "ss -tlnp",
            "who",
            "last -10",
            "cat /proc/loadavg",
            "ip addr",
            "iptables -L -n",
            "smbstatus",
        ])
        self.quick_combo.setMaximumWidth(220)
        self.quick_combo.currentIndexChanged.connect(self._quick_command_selected)
        input_layout.addWidget(self.quick_combo)

        layout.addLayout(input_layout)

    def refresh(self):
        """Обновить список серверов."""
        self.server_combo.clear()
        servers = db.get_all_servers()
        self._servers = {s['name']: s for s in servers}
        for s in servers:
            self.server_combo.addItem(f"{s['name']} ({s['ip_address']})", s['id'])

    def _toggle_connection(self):
        idx = self.server_combo.currentIndex()
        if idx < 0:
            return
        server_id = self.server_combo.currentData()
        server = db.get_server(server_id)
        if not server:
            return

        self._current_server = server
        self.connect_btn.setEnabled(False)
        self.connect_btn.setText("Подключение...")
        self.status_label.setText("● Подключение...")
        self.status_label.setStyleSheet(
            "color: #FF9F0A; font-size: 13px; padding: 4px 12px; "
            "background-color: #2e2a1a; border-radius: 4px;"
        )

        self._append_output(
            f"--- Подключение к {server['name']} ({server['ip_address']}) ---\n",
            '#0A84FF'
        )

        self._connect_worker = SSHConnectWorker(server)
        self._connect_worker.connected.connect(self._on_connected)
        self._connect_worker.error.connect(self._on_connect_error)
        self._connect_worker.start()

    def _on_connected(self, collector):
        self._collector = collector
        self.status_label.setText(f"● {self._current_server['name']}")
        self.status_label.setStyleSheet(
            "color: #30D158; font-size: 13px; padding: 4px 12px; "
            "background-color: #1a2e1a; border-radius: 4px;"
        )
        self.connect_btn.setVisible(False)
        self.disconnect_btn.setVisible(True)
        self.cmd_input.setEnabled(True)
        self.exec_btn.setEnabled(True)
        self.cmd_input.setFocus()

        self.prompt_label.setText(
            f"{self._current_server.get('ssh_user', 'root')}@"
            f"{self._current_server['name']} $"
        )
        self._append_output("Подключение установлено.\n", '#30D158')

        # Записываем в историю
        db.add_action(
            server_id=self._current_server['id'],
            server_name=self._current_server['name'],
            server_ip=self._current_server['ip_address'],
            action_type='ssh_terminal',
            command='SSH connect (terminal)',
            result='Подключение установлено',
            status='success'
        )

    def _on_connect_error(self, error_msg):
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Подключиться")
        self.status_label.setText("● Ошибка")
        self.status_label.setStyleSheet(
            "color: #FF453A; font-size: 13px; padding: 4px 12px; "
            "background-color: #2e1a1a; border-radius: 4px;"
        )
        self._append_output(f"Ошибка: {error_msg}\n", '#FF453A')

    def _disconnect(self):
        if self._collector:
            self._collector.disconnect()
            self._collector = None
        self.status_label.setText("● Отключено")
        self.status_label.setStyleSheet(
            "color: #FF453A; font-size: 13px; padding: 4px 12px; "
            "background-color: #2e1a1a; border-radius: 4px;"
        )
        self.connect_btn.setVisible(True)
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Подключиться")
        self.disconnect_btn.setVisible(False)
        self.cmd_input.setEnabled(False)
        self.exec_btn.setEnabled(False)
        self.prompt_label.setText("$")
        self._append_output("--- Отключено ---\n", '#FF9F0A')

    def _execute_command(self):
        cmd = self.cmd_input.text().strip()
        if not cmd or not self._collector:
            return

        self.cmd_input.clear()
        self._command_history.append(cmd)
        self._history_index = len(self._command_history)

        prompt = self.prompt_label.text()
        self._append_output(f"{prompt} {cmd}\n", '#0A84FF')

        self.cmd_input.setEnabled(False)
        self.exec_btn.setEnabled(False)

        self._cmd_worker = SSHCommandWorker(self._collector, cmd)
        self._cmd_worker.output_ready.connect(self._on_output)
        self._cmd_worker.error.connect(self._on_cmd_error)
        self._cmd_worker.start()

        # Записываем в историю
        if self._current_server:
            db.add_action(
                server_id=self._current_server['id'],
                server_name=self._current_server['name'],
                server_ip=self._current_server['ip_address'],
                action_type='ssh_terminal',
                command=cmd,
                result='(терминал)',
                status='success'
            )

    def _on_output(self, text, status):
        color_map = {'success': '#e5e5e5', 'error': '#FF453A', 'warning': '#FF9F0A'}
        color = color_map.get(status, '#e5e5e5')
        self._append_output(text + '\n', color)
        self.cmd_input.setEnabled(True)
        self.exec_btn.setEnabled(True)
        self.cmd_input.setFocus()

    def _on_cmd_error(self, error_msg):
        self._append_output(f"Ошибка: {error_msg}\n", '#FF453A')
        self.cmd_input.setEnabled(True)
        self.exec_btn.setEnabled(True)
        self.cmd_input.setFocus()

    def _quick_command_selected(self, index):
        if index > 0:
            cmd = self.quick_combo.itemText(index)
            self.cmd_input.setText(cmd)
            self.quick_combo.setCurrentIndex(0)
            if self._collector:
                self._execute_command()

    def _append_output(self, text, color='#e5e5e5'):
        cursor = self.terminal_output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        html = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        html = html.replace('\n', '<br>')
        cursor.insertHtml(f'<span style="color: {color};">{html}</span>')
        self.terminal_output.setTextCursor(cursor)
        self.terminal_output.ensureCursorVisible()

    def keyPressEvent(self, event):
        """Навигация по истории команд стрелками."""
        if event.key() == Qt.Key.Key_Up and self._command_history:
            self._history_index = max(0, self._history_index - 1)
            self.cmd_input.setText(self._command_history[self._history_index])
        elif event.key() == Qt.Key.Key_Down and self._command_history:
            self._history_index = min(len(self._command_history), self._history_index + 1)
            if self._history_index < len(self._command_history):
                self.cmd_input.setText(self._command_history[self._history_index])
            else:
                self.cmd_input.clear()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self._collector:
            self._collector.disconnect()
        super().closeEvent(event)
