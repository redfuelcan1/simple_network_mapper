"""
Графики производительности — рисуем через QPainter.
CPU, RAM, диски, Load Average — исторические данные.
macOS Dark Mode стиль.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QSizePolicy, QGridLayout,
    QScrollArea, QFrame
)
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QPainterPath, QFont

from db import database as db


class MiniChart(QWidget):
    """Маленький график-спарклайн для одной метрики."""

    def __init__(self, title="", color="#0A84FF", suffix="%", max_val=100, parent=None):
        super().__init__(parent)
        self.title = title
        self.color = QColor(color)
        self.suffix = suffix
        self.max_val = max_val
        self.data_points = []
        self.setMinimumHeight(120)
        self.setMinimumWidth(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_data(self, points: list, max_val=None):
        """points: list of float values."""
        self.data_points = points
        if max_val is not None:
            self.max_val = max_val
        self.update()

    def paintEvent(self, event):
        if not self.data_points:
            return

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        margin_top = 30
        margin_bottom = 20
        margin_left = 10
        margin_right = 10
        chart_w = w - margin_left - margin_right
        chart_h = h - margin_top - margin_bottom

        # Фон
        p.fillRect(self.rect(), QColor("#1e1e1e"))
        p.setPen(QColor("#3d3d3d"))
        p.drawRoundedRect(0, 0, w - 1, h - 1, 8, 8)

        # Заголовок
        p.setPen(QColor("#9a9a9a"))
        p.setFont(QFont("sans-serif", 10, QFont.Weight.Bold))
        p.drawText(margin_left + 4, 18, self.title)

        # Текущее значение
        current = self.data_points[-1] if self.data_points else 0
        p.setPen(self.color)
        p.setFont(QFont("sans-serif", 10, QFont.Weight.Bold))
        val_text = f"{current:.1f}{self.suffix}"
        p.drawText(w - margin_right - 60, 18, val_text)

        if len(self.data_points) < 2:
            p.end()
            return

        # Горизонтальные линии сетки
        p.setPen(QPen(QColor("#2b2b2b"), 1))
        for i in range(5):
            y = margin_top + chart_h * i / 4
            p.drawLine(int(margin_left), int(y), int(w - margin_right), int(y))

        # Построение пути
        max_v = self.max_val if self.max_val > 0 else 1
        n = len(self.data_points)
        step_x = chart_w / max(n - 1, 1)

        path = QPainterPath()
        fill_path = QPainterPath()

        for i, val in enumerate(self.data_points):
            x = margin_left + i * step_x
            y = margin_top + chart_h * (1 - min(val / max_v, 1.0))
            if i == 0:
                path.moveTo(x, y)
                fill_path.moveTo(x, margin_top + chart_h)
                fill_path.lineTo(x, y)
            else:
                path.lineTo(x, y)
                fill_path.lineTo(x, y)

        # Заливка градиентом
        last_x = margin_left + (n - 1) * step_x
        fill_path.lineTo(last_x, margin_top + chart_h)
        fill_path.closeSubpath()

        gradient = QLinearGradient(0, margin_top, 0, margin_top + chart_h)
        grad_color = QColor(self.color)
        grad_color.setAlpha(60)
        gradient.setColorAt(0, grad_color)
        grad_color.setAlpha(5)
        gradient.setColorAt(1, grad_color)
        p.fillPath(fill_path, gradient)

        # Линия графика
        pen = QPen(self.color, 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPath(path)

        # Точка на последнем значении
        last_y = margin_top + chart_h * (1 - min(self.data_points[-1] / max_v, 1.0))
        p.setBrush(self.color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(last_x, last_y), 4, 4)

        p.end()


class PerformanceChartsWidget(QWidget):
    """Страница графиков производительности."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_server_id = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(8)

        # Заголовок
        header = QHBoxLayout()
        title = QLabel("Производительность")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #ffffff;")
        header.addWidget(title)

        lbl = QLabel("Сервер:")
        lbl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        header.addWidget(lbl)

        self.server_combo = QComboBox()
        self.server_combo.setMinimumWidth(200)
        self.server_combo.currentIndexChanged.connect(self._on_server_changed)
        header.addWidget(self.server_combo)

        self.refresh_btn = QPushButton("Обновить")
        self.refresh_btn.setObjectName("btnPrimary")
        self.refresh_btn.clicked.connect(self._load_data)
        header.addWidget(self.refresh_btn)

        header.addStretch()
        layout.addLayout(header)

        # Сводка
        self.summary_label = QLabel("")
        self.summary_label.setStyleSheet("color: #9a9a9a; font-size: 12px;")
        layout.addWidget(self.summary_label)

        # Сетка графиков
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        charts_widget = QWidget()
        self.charts_grid = QGridLayout(charts_widget)
        self.charts_grid.setSpacing(10)
        self.charts_grid.setContentsMargins(0, 0, 0, 0)

        self.chart_cpu = MiniChart("CPU", "#0A84FF", "%", 100)
        self.chart_ram = MiniChart("RAM", "#BF5AF2", "%", 100)
        self.chart_load1 = MiniChart("Load 1m", "#FF9F0A", "", 10)
        self.chart_load5 = MiniChart("Load 5m", "#FF453A", "", 10)
        self.chart_disk = MiniChart("Диск", "#30D158", "%", 100)
        self.chart_net_rx = MiniChart("Net RX", "#64D2FF", " MB", 1000)
        self.chart_net_tx = MiniChart("Net TX", "#FFD60A", " MB", 1000)
        self.chart_load15 = MiniChart("Load 15m", "#FF375F", "", 10)

        self.charts_grid.addWidget(self.chart_cpu, 0, 0)
        self.charts_grid.addWidget(self.chart_ram, 0, 1)
        self.charts_grid.addWidget(self.chart_load1, 0, 2)
        self.charts_grid.addWidget(self.chart_load5, 0, 3)
        self.charts_grid.addWidget(self.chart_disk, 1, 0)
        self.charts_grid.addWidget(self.chart_net_rx, 1, 1)
        self.charts_grid.addWidget(self.chart_net_tx, 1, 2)
        self.charts_grid.addWidget(self.chart_load15, 1, 3)

        scroll.setWidget(charts_widget)
        layout.addWidget(scroll, 1)

    def refresh(self):
        """Обновить список серверов и данные."""
        current_id = self.server_combo.currentData()
        self.server_combo.blockSignals(True)
        self.server_combo.clear()
        servers = db.get_all_servers()
        for s in servers:
            self.server_combo.addItem(f"{s['name']} ({s['ip_address']})", s['id'])
        # Восстановить выбор
        if current_id is not None:
            for i in range(self.server_combo.count()):
                if self.server_combo.itemData(i) == current_id:
                    self.server_combo.setCurrentIndex(i)
                    break
        self.server_combo.blockSignals(False)
        self._load_data()

    def _on_server_changed(self, index):
        self._load_data()

    def _load_data(self):
        server_id = self.server_combo.currentData()
        if server_id is None:
            self.summary_label.setText("Выберите сервер")
            return

        self._current_server_id = server_id
        history = db.get_performance_history(server_id, limit=50)

        if not history:
            self.summary_label.setText(
                "Нет данных о производительности. Нажмите «Собрать информацию» на странице сервера."
            )
            for chart in [self.chart_cpu, self.chart_ram, self.chart_load1,
                          self.chart_load5, self.chart_disk, self.chart_net_rx,
                          self.chart_net_tx, self.chart_load15]:
                chart.set_data([])
            return

        # Разворачиваем в хронологическом порядке
        history.reverse()

        cpu_data = [h['cpu_percent'] or 0 for h in history]
        ram_data = []
        for h in history:
            total = h['ram_total_mb'] or 1
            used = h['ram_used_mb'] or 0
            ram_data.append(round(used / total * 100, 1) if total else 0)

        load1 = [h['load_1m'] or 0 for h in history]
        load5 = [h['load_5m'] or 0 for h in history]
        load15 = [h['load_15m'] or 0 for h in history]
        disk_data = [h['disk_used_percent'] or 0 for h in history]
        net_rx = [round((h['net_rx_bytes'] or 0) / 1048576, 1) for h in history]
        net_tx = [round((h['net_tx_bytes'] or 0) / 1048576, 1) for h in history]

        max_load = max(max(load1 + load5 + load15, default=1), 1)

        self.chart_cpu.set_data(cpu_data, 100)
        self.chart_ram.set_data(ram_data, 100)
        self.chart_load1.set_data(load1, max_load * 1.2)
        self.chart_load5.set_data(load5, max_load * 1.2)
        self.chart_load15.set_data(load15, max_load * 1.2)
        self.chart_disk.set_data(disk_data, 100)

        max_net = max(max(net_rx + net_tx, default=1), 1)
        self.chart_net_rx.set_data(net_rx, max_net * 1.2)
        self.chart_net_tx.set_data(net_tx, max_net * 1.2)

        last = history[-1]
        self.summary_label.setText(
            f"Точек данных: {len(history)} | "
            f"Последний: CPU {last.get('cpu_percent', '—')}%, "
            f"RAM {last.get('ram_used_mb', '—')}/{last.get('ram_total_mb', '—')} МБ, "
            f"Load: {last.get('load_1m', '—')}"
        )
