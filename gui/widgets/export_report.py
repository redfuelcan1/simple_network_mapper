"""
Экспорт отчётов — генерация HTML-отчётов по серверам.
macOS Dark Mode стиль.
"""

import os
import webbrowser
from datetime import datetime

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QCheckBox, QSizePolicy,
    QMessageBox, QFileDialog, QProgressBar, QGroupBox,
    QGridLayout
)
from PySide6.QtCore import Qt

from db import database as db


class ExportReportWidget(QWidget):
    """Страница экспорта отчётов."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(12)

        title = QLabel("Экспорт отчётов")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #ffffff;")
        layout.addWidget(title)

        desc = QLabel("Генерация HTML-отчёта по серверам с информацией о системе, "
                       "дисках, службах, Docker, SMB-шарах и конфигурациях.")
        desc.setStyleSheet("color: #9a9a9a; font-size: 12px;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # Выбор сервера
        server_layout = QHBoxLayout()
        lbl = QLabel("Сервер:")
        lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        server_layout.addWidget(lbl)

        self.server_combo = QComboBox()
        self.server_combo.addItem("Все серверы", None)
        self.server_combo.setMinimumWidth(250)
        server_layout.addWidget(self.server_combo)
        server_layout.addStretch()
        layout.addLayout(server_layout)

        # Разделы отчёта
        sections_group = QGroupBox("Разделы отчёта")
        sections_grid = QGridLayout(sections_group)
        sections_grid.setSpacing(8)

        self.cb_system = QCheckBox("Системная информация")
        self.cb_system.setChecked(True)
        self.cb_disks = QCheckBox("Диски")
        self.cb_disks.setChecked(True)
        self.cb_services = QCheckBox("Службы и порты")
        self.cb_services.setChecked(True)
        self.cb_docker = QCheckBox("Docker-контейнеры")
        self.cb_docker.setChecked(True)
        self.cb_smb = QCheckBox("SMB-шары")
        self.cb_smb.setChecked(True)
        self.cb_users = QCheckBox("Подключённые пользователи")
        self.cb_users.setChecked(True)
        self.cb_configs = QCheckBox("Конфигурации")
        self.cb_configs.setChecked(True)
        self.cb_performance = QCheckBox("Производительность")
        self.cb_performance.setChecked(True)

        sections_grid.addWidget(self.cb_system, 0, 0)
        sections_grid.addWidget(self.cb_disks, 0, 1)
        sections_grid.addWidget(self.cb_services, 0, 2)
        sections_grid.addWidget(self.cb_docker, 1, 0)
        sections_grid.addWidget(self.cb_smb, 1, 1)
        sections_grid.addWidget(self.cb_users, 1, 2)
        sections_grid.addWidget(self.cb_configs, 2, 0)
        sections_grid.addWidget(self.cb_performance, 2, 1)

        layout.addWidget(sections_group)

        # Кнопки
        btn_layout = QHBoxLayout()
        self.export_btn = QPushButton("Экспортировать HTML")
        self.export_btn.setObjectName("btnPrimary")
        self.export_btn.clicked.connect(self._export_html)
        btn_layout.addWidget(self.export_btn)

        self.open_btn = QPushButton("Открыть последний отчёт")
        self.open_btn.setObjectName("btnSuccess")
        self.open_btn.clicked.connect(self._open_last)
        self.open_btn.setEnabled(False)
        btn_layout.addWidget(self.open_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.progress.setMaximumHeight(4)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #9a9a9a; font-size: 12px;")
        layout.addWidget(self.status_label)

        layout.addStretch()

        self._last_report_path = None

    def refresh(self):
        current_data = self.server_combo.currentData()
        self.server_combo.clear()
        self.server_combo.addItem("Все серверы", None)
        servers = db.get_all_servers()
        for s in servers:
            self.server_combo.addItem(f"{s['name']} ({s['ip_address']})", s['id'])

    def _export_html(self):
        server_id = self.server_combo.currentData()
        if server_id is not None:
            servers = [db.get_server(server_id)]
        else:
            servers = db.get_all_servers()

        if not servers:
            QMessageBox.information(self, "Нет данных", "Серверы не найдены.")
            return

        self.progress.setVisible(True)
        self.progress.setRange(0, len(servers))
        self.progress.setValue(0)

        report_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                                  "data", "reports")
        os.makedirs(report_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"report_{timestamp}.html"
        filepath = os.path.join(report_dir, filename)

        html = self._generate_html(servers)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html)

        self.progress.setVisible(False)
        self._last_report_path = filepath
        self.open_btn.setEnabled(True)
        self.status_label.setText(f"Отчёт сохранён: {filepath}")

        db.add_action(
            server_id=server_id,
            server_name='Все' if server_id is None else servers[0]['name'],
            server_ip='',
            action_type='export_report',
            command=f'Экспорт HTML: {filename}',
            result=f'Серверов: {len(servers)}',
            status='success'
        )

    def _open_last(self):
        if self._last_report_path and os.path.exists(self._last_report_path):
            webbrowser.open(f'file://{self._last_report_path}')

    def _generate_html(self, servers):
        """Генерировать HTML-отчёт."""
        now = datetime.now().strftime("%d.%m.%Y %H:%M")
        html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>Network Mapper — Отчёт {now}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, 'SF Pro Text', 'Segoe UI', sans-serif;
         background: #1e1e1e; color: #e5e5e5; padding: 20px; }}
  h1 {{ color: #0A84FF; font-size: 24px; margin-bottom: 5px; }}
  h2 {{ color: #ffffff; font-size: 18px; margin: 20px 0 10px; padding: 10px;
       background: #2b2b2b; border-radius: 8px; border-left: 3px solid #0A84FF; }}
  h3 {{ color: #9a9a9a; font-size: 14px; margin: 12px 0 6px; text-transform: uppercase; }}
  .meta {{ color: #6e6e6e; font-size: 12px; margin-bottom: 20px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0 16px; }}
  th {{ background: #262626; color: #9a9a9a; text-align: left; padding: 8px 12px;
       font-size: 11px; font-weight: 600; border-bottom: 1px solid #3d3d3d; }}
  td {{ padding: 6px 12px; border-bottom: 1px solid #333; font-size: 13px; }}
  tr:nth-child(even) {{ background: #262626; }}
  .online {{ color: #30D158; font-weight: bold; }}
  .offline {{ color: #FF453A; font-weight: bold; }}
  .warn {{ color: #FF9F0A; }}
  .info-row {{ display: flex; padding: 4px 0; }}
  .info-label {{ color: #9a9a9a; min-width: 150px; }}
  .info-value {{ color: #e5e5e5; }}
  pre {{ background: #1a1a1a; color: #00ff41; padding: 10px; border-radius: 6px;
        overflow-x: auto; font-size: 11px; max-height: 300px; overflow-y: auto;
        border: 1px solid #3d3d3d; }}
  .card {{ background: #2b2b2b; border-radius: 8px; padding: 16px; margin: 8px 0;
          border: 1px solid #3d3d3d; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; }}
  .badge-green {{ background: #1a2e1a; color: #30D158; }}
  .badge-red {{ background: #2e1a1a; color: #FF453A; }}
  .badge-orange {{ background: #2e2a1a; color: #FF9F0A; }}
  .badge-blue {{ background: rgba(10,132,255,0.2); color: #0A84FF; }}
</style>
</head>
<body>
<h1>Network Mapper — Отчёт</h1>
<p class="meta">Дата: {now} | Серверов: {len(servers)}</p>
"""

        for i, srv in enumerate(servers):
            self.progress.setValue(i + 1)
            sid = srv['id']
            last_scan = db.get_last_scan_result(sid)
            is_alive = last_scan and last_scan['is_alive'] if last_scan else False
            status_cls = "online" if is_alive else "offline"
            status_text = "Онлайн" if is_alive else "Оффлайн"

            html += f'<h2>{srv["name"]} ({srv["ip_address"]}) '
            html += f'<span class="{status_cls}" style="font-size:14px">'
            html += f'● {status_text}</span></h2>\n'

            # Системная информация
            if self.cb_system.isChecked():
                info = db.get_latest_system_info(sid)
                if info:
                    html += '<h3>Системная информация</h3><div class="card">'
                    fields = [
                        ("Hostname", info.get('hostname')),
                        ("ОС", f"{info.get('os_name', '')} {info.get('os_version', '')}"),
                        ("Ядро", info.get('kernel_version')),
                        ("CPU", f"{info.get('cpu_model', '')} ({info.get('cpu_cores', '—')} ядер)"),
                        ("RAM", f"{info.get('ram_used_mb', '—')} / {info.get('ram_total_mb', '—')} МБ"),
                        ("Uptime", info.get('uptime')),
                        ("Load Average", info.get('load_average')),
                    ]
                    for label, val in fields:
                        html += f'<div class="info-row">'
                        html += f'<span class="info-label">{label}</span>'
                        html += f'<span class="info-value">{val or "—"}</span></div>'
                    html += '</div>'

            # Диски
            if self.cb_disks.isChecked():
                disks = db.get_disk_info(sid)
                if disks:
                    html += '<h3>Диски</h3><table>'
                    html += '<tr><th>Устройство</th><th>Точка</th><th>ФС</th>'
                    html += '<th>Всего</th><th>Занято</th><th>%</th></tr>'
                    for d in disks:
                        pct = d.get('use_percent', 0)
                        cls = 'warn' if pct > 75 else ('offline' if pct > 90 else '')
                        html += f'<tr><td>{d["device"]}</td><td>{d["mount_point"]}</td>'
                        html += f'<td>{d["filesystem"]}</td><td>{d["total_gb"]:.1f} ГБ</td>'
                        html += f'<td>{d["used_gb"]:.1f} ГБ</td>'
                        html += f'<td class="{cls}">{pct:.0f}%</td></tr>'
                    html += '</table>'

            # Службы
            if self.cb_services.isChecked():
                services = db.get_services(sid)
                if services:
                    html += '<h3>Службы и порты</h3><table>'
                    html += '<tr><th>Служба</th><th>Порт</th><th>Протокол</th><th>Статус</th></tr>'
                    for svc in services[:30]:
                        st = svc.get('status', '')
                        cls = 'online' if st in ('running', 'listening') else ''
                        html += f'<tr><td>{svc["service_name"]}</td>'
                        html += f'<td>{svc.get("port") or "—"}</td>'
                        html += f'<td>{svc.get("protocol", "")}</td>'
                        html += f'<td class="{cls}">{st}</td></tr>'
                    html += '</table>'

            # Docker
            if self.cb_docker.isChecked():
                containers = db.get_docker_containers(sid)
                if containers:
                    html += '<h3>Docker-контейнеры</h3><table>'
                    html += '<tr><th>Имя</th><th>Образ</th><th>Статус</th>'
                    html += '<th>CPU</th><th>RAM</th><th>Порты</th></tr>'
                    for c in containers:
                        cls = 'online' if c['is_running'] else 'offline'
                        html += f'<tr><td>{c["name"]}</td><td>{c["image"]}</td>'
                        html += f'<td class="{cls}">{c["status"]}</td>'
                        html += f'<td>{c["cpu_percent"]}</td><td>{c["mem_usage"]}</td>'
                        html += f'<td>{c["ports"]}</td></tr>'
                    html += '</table>'

            # SMB-шары
            if self.cb_smb.isChecked():
                shares = db.get_smb_shares(sid)
                if shares:
                    html += '<h3>SMB-шары</h3><table>'
                    html += '<tr><th>Имя</th><th>Путь</th><th>RO</th><th>Guest</th><th>Подкл.</th></tr>'
                    for s in shares:
                        ro = 'Да' if s.get('read_only') == 1 else 'Нет'
                        go = 'Да' if s.get('guest_ok') == 1 else 'Нет'
                        html += f'<tr><td>{s["share_name"]}</td><td>{s["path"]}</td>'
                        html += f'<td>{ro}</td><td>{go}</td>'
                        html += f'<td>{s.get("active_connections", 0)}</td></tr>'
                    html += '</table>'

            # Пользователи
            if self.cb_users.isChecked():
                users = db.get_connected_users(sid)
                if users:
                    html += '<h3>Подключённые пользователи</h3><table>'
                    html += '<tr><th>Пользователь</th><th>Тип</th><th>Хост</th><th>Время</th></tr>'
                    for u in users:
                        badge = 'badge-blue' if u['session_type'] == 'ssh' else (
                            'badge-orange' if u['session_type'] == 'smb' else 'badge-green')
                        html += f'<tr><td>{u["username"]}</td>'
                        html += f'<td><span class="badge {badge}">{u["session_type"].upper()}</span></td>'
                        html += f'<td>{u["remote_host"]}</td>'
                        html += f'<td>{u["login_time"]}</td></tr>'
                    html += '</table>'

            # Конфигурации
            if self.cb_configs.isChecked():
                configs = db.get_config_backups(sid, latest_only=True)
                if configs:
                    html += '<h3>Конфигурации</h3>'
                    for cfg in configs:
                        content = (cfg['content']
                                   .replace('&', '&amp;')
                                   .replace('<', '&lt;')
                                   .replace('>', '&gt;'))
                        html += f'<div class="card">'
                        html += f'<strong>{cfg["description"]}</strong> '
                        html += f'<span style="color:#6e6e6e">({cfg["path"]}, v{cfg["version"]})</span>'
                        html += f'<pre>{content[:3000]}</pre></div>'

        html += "</body></html>"
        return html
