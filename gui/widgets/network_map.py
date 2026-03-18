"""
Виджет графической карты сети — macOS Dark стиль.
Функционал:
  - Визуализация серверов как узлов графа с force-directed layout
  - Ручное добавление/удаление элементов (сервер, коммутатор, роутер, облако, устройство)
  - Логические блоки (группировка) — прямоугольные зоны с заголовком
  - Перетаскивание узлов и блоков мышью
  - Контекстное меню (ПКМ) на узлах и блоках
  - Соединение узлов линиями
"""

import math
import random
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QSizePolicy, QToolTip, QMenu, QDialog,
    QFormLayout, QLineEdit, QComboBox, QMessageBox,
    QColorDialog, QInputDialog
)
from PySide6.QtCore import Qt, QPointF, QRectF, QTimer, Signal
from PySide6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont,
    QLinearGradient, QPainterPath, QMouseEvent, QPaintEvent,
    QResizeEvent, QRadialGradient
)

from db import database as db


# ─────────────────── Модели данных ───────────────────

NODE_TYPES = {
    "server":   {"label": "Сервер",     "icon": "SRV", "default_color": "#30D158"},
    "switch":   {"label": "Коммутатор", "icon": "SW",  "default_color": "#FF9F0A"},
    "router":   {"label": "Роутер",     "icon": "RT",  "default_color": "#0A84FF"},
    "cloud":    {"label": "Облако",     "icon": "CLD", "default_color": "#BF5AF2"},
    "device":   {"label": "Устройство", "icon": "DEV", "default_color": "#FF6482"},
    "firewall": {"label": "Файрвол",    "icon": "FW",  "default_color": "#FF6723"},
    "center":   {"label": "Центр сети", "icon": "NET", "default_color": "#0A84FF"},
    "group":    {"label": "Группа",     "icon": "GRP", "default_color": "#3a3a3a"},
}


class NetworkNode:
    """Узел на карте сети."""
    def __init__(self, node_id: str, label: str, sublabel: str = "",
                 node_type: str = "server", group: str = "",
                 is_alive: bool = None, server_data: dict = None,
                 custom_color: str = None):
        self.node_id = node_id
        self.label = label
        self.sublabel = sublabel
        self.node_type = node_type
        self.group = group
        self.is_alive = is_alive
        self.server_data = server_data
        self.x = 0.0
        self.y = 0.0
        self.radius = 24
        self.dragging = False
        self.selected = False
        self.custom_color = custom_color  # ручной цвет
        self.is_manual = server_data is None and node_type not in ("center", "group")

    @property
    def color(self) -> QColor:
        if self.custom_color:
            return QColor(self.custom_color)
        info = NODE_TYPES.get(self.node_type, {})
        if self.node_type == "server":
            if self.is_alive is True:
                return QColor("#30D158")
            if self.is_alive is False:
                return QColor("#FF453A")
            return QColor("#6e6e6e")
        return QColor(info.get("default_color", "#5a6080"))

    @property
    def border_color(self) -> QColor:
        if self.selected:
            return QColor("#ffffff")
        return self.color.lighter(140)

    @property
    def icon_text(self) -> str:
        return NODE_TYPES.get(self.node_type, {}).get("icon", "?")


class NetworkEdge:
    """Связь между узлами."""
    def __init__(self, source: NetworkNode, target: NetworkNode):
        self.source = source
        self.target = target


class LogicalBlock:
    """Логический блок — прямоугольная зона на карте."""
    def __init__(self, block_id: str, label: str, x: float, y: float,
                 w: float = 200, h: float = 150,
                 color: str = "#00d4ff"):
        self.block_id = block_id
        self.label = label
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.color = color
        self.dragging = False
        self.resizing = False
        self.selected = False


# ─────────────────── Диалог добавления элемента ───────────────────

class AddElementDialog(QDialog):
    """Диалог для добавления элемента на карту."""
    def __init__(self, parent=None, element_type="node"):
        super().__init__(parent)
        self.element_type = element_type
        self.setWindowTitle(
            "Добавить элемент" if element_type == "node" else "Создать логический блок"
        )
        self.setMinimumWidth(380)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        form = QFormLayout()
        form.setSpacing(8)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Например: Core Switch 1")
        form.addRow("Название:", self.name_edit)

        if self.element_type == "node":
            self.type_combo = QComboBox()
            for key, info in NODE_TYPES.items():
                if key not in ("center", "group"):
                    self.type_combo.addItem(info["label"], key)
            form.addRow("Тип:", self.type_combo)

            self.ip_edit = QLineEdit()
            self.ip_edit.setPlaceholderText("IP-адрес (необязательно)")
            form.addRow("IP / описание:", self.ip_edit)

        self.color_btn = QPushButton("Выбрать цвет")
        self.selected_color = None
        self.color_btn.clicked.connect(self._pick_color)
        form.addRow("Цвет:", self.color_btn)

        layout.addLayout(form)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        ok_btn = QPushButton("Добавить")
        ok_btn.setObjectName("btnPrimary")
        ok_btn.clicked.connect(self._accept)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

    def _pick_color(self):
        color = QColorDialog.getColor(QColor("#00d4ff"), self, "Выберите цвет")
        if color.isValid():
            self.selected_color = color.name()
            self.color_btn.setStyleSheet(
                f"background: {self.selected_color}; color: #ffffff; border-radius: 8px;"
            )

    def _accept(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Ошибка", "Введите название элемента")
            return
        self.accept()

    def get_data(self) -> dict:
        data = {"name": self.name_edit.text().strip(), "color": self.selected_color}
        if self.element_type == "node":
            data["node_type"] = self.type_combo.currentData()
            data["sublabel"] = self.ip_edit.text().strip()
        return data


# ─────────────────── Canvas ───────────────────

class NetworkMapCanvas(QWidget):
    """Canvas карты сети — macOS Dark, с управлением элементами."""

    node_clicked = Signal(dict)  # server_data

    def __init__(self, parent=None):
        super().__init__(parent)
        self.nodes: list[NetworkNode] = []
        self.edges: list[NetworkEdge] = []
        self.blocks: list[LogicalBlock] = []

        self._dragged_node: NetworkNode = None
        self._dragged_block: LogicalBlock = None
        self._resizing_block: LogicalBlock = None
        self._mouse_offset = QPointF(0, 0)
        self._hover_node: NetworkNode = None
        self._selected_node: NetworkNode = None
        self._connecting_from: NetworkNode = None  # режим соединения

        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(300)

        self._sim_timer = QTimer(self)
        self._sim_timer.timeout.connect(self._simulation_step)
        self._sim_iterations = 0

        self._manual_node_counter = 0
        self._block_counter = 0

    # ─── Публичные методы ───

    def set_data(self, nodes: list, edges: list):
        self.nodes = nodes
        self.edges = edges
        self._layout_initial()
        self._sim_iterations = 0
        self._sim_timer.start(30)
        self.update()

    def add_manual_node(self, name: str, node_type: str,
                        sublabel: str = "", color: str = None):
        """Добавить пользовательский элемент."""
        self._manual_node_counter += 1
        nid = f"manual_{self._manual_node_counter}"
        node = NetworkNode(nid, name, sublabel, node_type,
                           custom_color=color)
        w, h = self.width() or 800, self.height() or 600
        node.x = w / 2 + random.uniform(-100, 100)
        node.y = h / 2 + random.uniform(-100, 100)
        node.radius = 22
        self.nodes.append(node)
        self._restart_sim()
        self.update()

    def add_logical_block(self, label: str, color: str = None):
        """Добавить логический блок."""
        self._block_counter += 1
        bid = f"block_{self._block_counter}"
        w, h = self.width() or 800, self.height() or 600
        block = LogicalBlock(
            bid, label,
            w / 2 - 100 + random.uniform(-50, 50),
            h / 2 - 75 + random.uniform(-50, 50),
            220, 160,
            color or "#00d4ff"
        )
        self.blocks.append(block)
        self.update()

    def delete_selected(self):
        """Удалить выбранный элемент."""
        if self._selected_node:
            node = self._selected_node
            if node.node_type == "center":
                return  # не удаляем центральный узел
            # Удалить связи
            self.edges = [e for e in self.edges
                          if e.source is not node and e.target is not node]
            self.nodes.remove(node)
            self._selected_node = None
            self.update()
            return True

        # Проверить выбранный блок
        for block in self.blocks:
            if block.selected:
                self.blocks.remove(block)
                self.update()
                return True
        return False

    # ─── Layout и физика ───

    def _layout_initial(self):
        w = self.width() or 800
        h = self.height() or 600
        cx, cy = w / 2, h / 2

        for n in self.nodes:
            if n.node_type == "center":
                n.x, n.y = cx, cy
                n.radius = 32
                break

        group_nodes = [n for n in self.nodes if n.node_type == "group"]
        group_radius = min(w, h) * 0.28
        for i, gn in enumerate(group_nodes):
            angle = 2 * math.pi * i / max(len(group_nodes), 1) - math.pi / 2
            gn.x = cx + group_radius * math.cos(angle)
            gn.y = cy + group_radius * math.sin(angle)
            gn.radius = 22

        server_nodes = [n for n in self.nodes if n.node_type not in ("center", "group") and not n.is_manual]
        group_map = {}
        for gn in group_nodes:
            group_map[gn.label] = gn

        for sn in server_nodes:
            sn.radius = 18
            parent = group_map.get(sn.group)
            if parent:
                angle = random.uniform(0, 2 * math.pi)
                dist = random.uniform(60, 110)
                sn.x = parent.x + dist * math.cos(angle)
                sn.y = parent.y + dist * math.sin(angle)
            else:
                sn.x = cx + random.uniform(-200, 200)
                sn.y = cy + random.uniform(-200, 200)

    def _restart_sim(self):
        self._sim_iterations = max(0, self._sim_iterations - 40)
        if not self._sim_timer.isActive():
            self._sim_timer.start(30)

    def _simulation_step(self):
        if self._sim_iterations > 120:
            self._sim_timer.stop()
            return
        self._sim_iterations += 1
        alpha = max(0.01, 1.0 - self._sim_iterations / 120)

        for i, a in enumerate(self.nodes):
            if a.dragging:
                continue
            for b in self.nodes[i + 1:]:
                if b.dragging:
                    continue
                dx = a.x - b.x
                dy = a.y - b.y
                dist = max(math.sqrt(dx * dx + dy * dy), 1)
                force = 3000 * alpha / (dist * dist)
                fx = dx / dist * force
                fy = dy / dist * force
                a.x += fx
                a.y += fy
                b.x -= fx
                b.y -= fy

        for e in self.edges:
            s, t = e.source, e.target
            dx = t.x - s.x
            dy = t.y - s.y
            dist = max(math.sqrt(dx * dx + dy * dy), 1)
            ideal = 120 if t.node_type not in ("center", "group") else 160
            force = (dist - ideal) * 0.04 * alpha
            fx = dx / dist * force
            fy = dy / dist * force
            if not s.dragging:
                s.x += fx
                s.y += fy
            if not t.dragging:
                t.x -= fx
                t.y -= fy

        w, h = self.width(), self.height()
        for n in self.nodes:
            if not n.dragging:
                n.x = max(n.radius + 4, min(w - n.radius - 4, n.x))
                n.y = max(n.radius + 4, min(h - n.radius - 4, n.y))

        self.update()

    # ─── Отрисовка ───

    def paintEvent(self, event: QPaintEvent):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Фон — тёмно-серый (macOS)
        painter.fillRect(self.rect(), QColor("#1e1e1e"))

        # Сетка — тонкая серая
        pen = QPen(QColor(60, 60, 60, 50), 1, Qt.PenStyle.DotLine)
        painter.setPen(pen)
        step = 50
        for x in range(0, self.width(), step):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), step):
            painter.drawLine(0, y, self.width(), y)

        # Рисуем логические блоки (под узлами)
        for block in self.blocks:
            self._draw_block(painter, block)

        # Рисуем связи
        for e in self.edges:
            self._draw_edge(painter, e)

        # Линия соединения (если в режиме)
        if self._connecting_from and self._hover_node and self._hover_node is not self._connecting_from:
            painter.setPen(QPen(QColor(10, 132, 255, 140), 2, Qt.PenStyle.DashLine))
            painter.drawLine(
                QPointF(self._connecting_from.x, self._connecting_from.y),
                QPointF(self._hover_node.x, self._hover_node.y)
            )

        # Рисуем узлы
        for n in sorted(self.nodes, key=lambda n: {"group": 0, "server": 1, "center": 2}.get(n.node_type, 1)):
            self._draw_node(painter, n)

        painter.end()

    def _draw_block(self, painter: QPainter, block: LogicalBlock):
        """Рисуем логический блок — прямоугольник macOS-стиль."""
        rect = QRectF(block.x, block.y, block.w, block.h)
        c = QColor(block.color)

        # Заливка — полупрозрачная
        fill = QColor(c.red(), c.green(), c.blue(), 18)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(fill))

        path = QPainterPath()
        path.addRoundedRect(rect, 12, 12)
        painter.drawPath(path)

        # Рамка — светящаяся
        border_alpha = 70 if block.selected else 35
        border_c = QColor(c.red(), c.green(), c.blue(), border_alpha)
        painter.setPen(QPen(border_c, 2 if block.selected else 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 12, 12)

        # Заголовок блока
        painter.setPen(QColor(c.red(), c.green(), c.blue(), 180))
        font = QFont("Segoe UI", 10, QFont.Weight.Bold)
        painter.setFont(font)
        title_rect = QRectF(block.x + 10, block.y + 6, block.w - 20, 22)
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         block.label)

        # Маркер ресайза (нижний правый угол)
        rx, ry = block.x + block.w - 14, block.y + block.h - 14
        painter.setPen(QPen(QColor(c.red(), c.green(), c.blue(), 60), 1))
        painter.drawLine(QPointF(rx + 10, ry), QPointF(rx, ry + 10))
        painter.drawLine(QPointF(rx + 10, ry + 4), QPointF(rx + 4, ry + 10))

    def _draw_edge(self, painter: QPainter, edge: NetworkEdge):
        s, t = edge.source, edge.target
        gradient = QLinearGradient(s.x, s.y, t.x, t.y)
        gradient.setColorAt(0, QColor(s.color.red(), s.color.green(), s.color.blue(), 60))
        gradient.setColorAt(1, QColor(t.color.red(), t.color.green(), t.color.blue(), 60))
        pen = QPen(QBrush(gradient), 1.5)
        painter.setPen(pen)
        painter.drawLine(QPointF(s.x, s.y), QPointF(t.x, t.y))

    def _draw_node(self, painter: QPainter, node: NetworkNode):
        is_hover = node is self._hover_node
        is_selected = node.selected
        r = node.radius + (4 if is_hover else (2 if is_selected else 0))

        # Свечение — стеклянное (всегда для center, по hover для остальных)
        if node.node_type == "center" or is_hover or is_selected:
            glow_alpha = 50 if is_selected else (35 if is_hover else 25)
            glow_r = r + 12
            glow_grad = QRadialGradient(node.x, node.y, glow_r)
            glow_grad.setColorAt(0, QColor(node.color.red(), node.color.green(), node.color.blue(), glow_alpha))
            glow_grad.setColorAt(1, QColor(node.color.red(), node.color.green(), node.color.blue(), 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(glow_grad))
            painter.drawEllipse(QPointF(node.x, node.y), glow_r, glow_r)

        # Основной круг — стеклянный градиент
        node_grad = QRadialGradient(node.x - r * 0.3, node.y - r * 0.3, r * 1.4)
        node_grad.setColorAt(0, QColor(node.color.red(), node.color.green(), node.color.blue(), 200))
        node_grad.setColorAt(1, QColor(node.color.red() // 2, node.color.green() // 2, node.color.blue() // 2, 180))

        border_width = 2.5 if is_selected else 2
        painter.setPen(QPen(node.border_color, border_width))
        painter.setBrush(QBrush(node_grad))
        painter.drawEllipse(QPointF(node.x, node.y), r, r)

        # Иконка внутри узла
        self._draw_node_icon(painter, node, r)

        # Подпись
        painter.setPen(QColor("#e5e5e5"))
        label_font = QFont("Segoe UI", 9)
        painter.setFont(label_font)
        label_rect = QRectF(node.x - 60, node.y + r + 3, 120, 16)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, node.label)

        if node.sublabel:
            painter.setPen(QColor("#9a9a9a"))
            sub_font = QFont("Segoe UI", 8)
            painter.setFont(sub_font)
            sub_rect = QRectF(node.x - 60, node.y + r + 17, 120, 14)
            painter.drawText(sub_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, node.sublabel)

    # ─── Иконки узлов ───

    def _draw_node_icon(self, painter: QPainter, node: NetworkNode, r: float):
        """Рисуем иконку внутри узла в зависимости от типа."""
        cx, cy = node.x, node.y
        painter.setPen(QPen(QColor("#ffffff"), 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        s = r * 0.45  # масштаб иконки

        ntype = node.node_type

        if ntype == "server":
            self._icon_server(painter, cx, cy, s)
        elif ntype == "switch":
            self._icon_switch(painter, cx, cy, s)
        elif ntype == "router":
            self._icon_router(painter, cx, cy, s)
        elif ntype == "cloud":
            self._icon_cloud(painter, cx, cy, s)
        elif ntype == "firewall":
            self._icon_firewall(painter, cx, cy, s)
        elif ntype == "device":
            self._icon_device(painter, cx, cy, s)
        elif ntype == "center":
            self._icon_center(painter, cx, cy, s)
        elif ntype == "group":
            self._icon_group(painter, cx, cy, s)
        else:
            # Fallback — текст
            painter.setPen(QColor("#ffffff"))
            font = QFont("Segoe UI", 8, QFont.Weight.Bold)
            painter.setFont(font)
            painter.drawText(
                QRectF(cx - r, cy - r, r * 2, r * 2),
                Qt.AlignmentFlag.AlignCenter, node.icon_text
            )

    def _icon_server(self, p: QPainter, cx: float, cy: float, s: float):
        """Серверная стойка — три блока друг на друге."""
        pen = QPen(QColor("#ffffff"), 1.4)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        bw, bh = s * 1.8, s * 0.55
        gap = s * 0.15
        top_y = cy - (bh * 3 + gap * 2) / 2
        for i in range(3):
            y = top_y + i * (bh + gap)
            p.drawRoundedRect(QRectF(cx - bw / 2, y, bw, bh), 2, 2)
            # Индикатор (точка справа)
            dot_r = s * 0.12
            p.setBrush(QBrush(QColor("#ffffff")))
            p.drawEllipse(QPointF(cx + bw / 2 - s * 0.35, y + bh / 2), dot_r, dot_r)
            p.setBrush(Qt.BrushStyle.NoBrush)

    def _icon_switch(self, p: QPainter, cx: float, cy: float, s: float):
        """Коммутатор — прямоугольник с портами снизу."""
        pen = QPen(QColor("#ffffff"), 1.4)
        p.setPen(pen)
        bw, bh = s * 2.0, s * 0.9
        p.drawRoundedRect(QRectF(cx - bw / 2, cy - bh / 2 - s * 0.15, bw, bh), 3, 3)
        # Порты — маленькие квадратики снизу
        port_w = s * 0.28
        port_h = s * 0.22
        port_y = cy + bh / 2 - s * 0.15 + s * 0.12
        num_ports = 4
        total_w = num_ports * port_w + (num_ports - 1) * s * 0.12
        start_x = cx - total_w / 2
        for i in range(num_ports):
            px = start_x + i * (port_w + s * 0.12)
            p.drawRect(QRectF(px, port_y, port_w, port_h))

    def _icon_router(self, p: QPainter, cx: float, cy: float, s: float):
        """Роутер — круг с крестом из стрелок."""
        pen = QPen(QColor("#ffffff"), 1.4)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        r = s * 0.9
        p.drawEllipse(QPointF(cx, cy), r, r)
        # Крест внутри
        arm = r * 0.55
        p.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))
        p.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
        # Стрелки на концах
        ar = s * 0.2
        # Верх
        p.drawLine(QPointF(cx, cy - arm), QPointF(cx - ar, cy - arm + ar))
        p.drawLine(QPointF(cx, cy - arm), QPointF(cx + ar, cy - arm + ar))
        # Право
        p.drawLine(QPointF(cx + arm, cy), QPointF(cx + arm - ar, cy - ar))
        p.drawLine(QPointF(cx + arm, cy), QPointF(cx + arm - ar, cy + ar))

    def _icon_cloud(self, p: QPainter, cx: float, cy: float, s: float):
        """Облако — три дуги сверху, плоский низ."""
        pen = QPen(QColor("#ffffff"), 1.4)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        w, h = s * 2.0, s * 1.2
        x0, y0 = cx - w / 2, cy - h / 3
        # Нижняя линия
        path.moveTo(x0, y0 + h * 0.5)
        path.lineTo(x0 + w, y0 + h * 0.5)
        # Правая дуга
        path.arcTo(QRectF(x0 + w * 0.55, y0 - h * 0.05, w * 0.5, h * 0.65), -10, 180)
        # Центральная дуга (большая)
        path.arcTo(QRectF(x0 + w * 0.15, y0 - h * 0.35, w * 0.55, h * 0.7), 20, 150)
        # Левая дуга
        path.arcTo(QRectF(x0 - w * 0.05, y0 - h * 0.05, w * 0.45, h * 0.6), 30, 160)
        path.closeSubpath()
        p.drawPath(path)

    def _icon_firewall(self, p: QPainter, cx: float, cy: float, s: float):
        """Файрвол — щит."""
        pen = QPen(QColor("#ffffff"), 1.5)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        w, h = s * 1.5, s * 1.8
        top = cy - h / 2
        path.moveTo(cx, top)
        path.lineTo(cx + w / 2, top + h * 0.2)
        path.lineTo(cx + w / 2, top + h * 0.55)
        path.quadTo(cx + w * 0.3, top + h * 0.85, cx, top + h)
        path.quadTo(cx - w * 0.3, top + h * 0.85, cx - w / 2, top + h * 0.55)
        path.lineTo(cx - w / 2, top + h * 0.2)
        path.closeSubpath()
        p.drawPath(path)
        # Горизонтальная линия внутри
        mid_y = cy + s * 0.05
        p.drawLine(QPointF(cx - w * 0.32, mid_y), QPointF(cx + w * 0.32, mid_y))

    def _icon_device(self, p: QPainter, cx: float, cy: float, s: float):
        """Устройство — монитор."""
        pen = QPen(QColor("#ffffff"), 1.4)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Экран
        sw, sh = s * 1.8, s * 1.2
        screen_y = cy - sh / 2 - s * 0.15
        p.drawRoundedRect(QRectF(cx - sw / 2, screen_y, sw, sh), 2, 2)
        # Ножка
        stand_y = screen_y + sh
        p.drawLine(QPointF(cx, stand_y), QPointF(cx, stand_y + s * 0.3))
        # Подставка
        base_w = s * 1.0
        base_y = stand_y + s * 0.3
        p.drawLine(QPointF(cx - base_w / 2, base_y), QPointF(cx + base_w / 2, base_y))

    def _icon_center(self, p: QPainter, cx: float, cy: float, s: float):
        """Центр сети — глобус с сеткой."""
        pen = QPen(QColor("#ffffff"), 1.4)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        r = s * 1.0
        # Внешний круг
        p.drawEllipse(QPointF(cx, cy), r, r)
        # Вертикальный эллипс
        p.drawEllipse(QPointF(cx, cy), r * 0.45, r)
        # Горизонтальная линия
        p.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))
        # Верхняя и нижняя дуги
        p.drawEllipse(QPointF(cx, cy - r * 0.45), r, r * 0.2)
        p.drawEllipse(QPointF(cx, cy + r * 0.45), r, r * 0.2)

    def _icon_group(self, p: QPainter, cx: float, cy: float, s: float):
        """Группа — папка."""
        pen = QPen(QColor("#ffffff"), 1.4)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        w, h = s * 1.8, s * 1.3
        x0, y0 = cx - w / 2, cy - h / 2 + s * 0.1
        # Ушко папки
        tab_w = w * 0.4
        tab_h = h * 0.2
        path = QPainterPath()
        path.moveTo(x0, y0)
        path.lineTo(x0 + tab_w * 0.15, y0 - tab_h)
        path.lineTo(x0 + tab_w, y0 - tab_h)
        path.lineTo(x0 + tab_w + tab_h * 0.5, y0)
        # Тело папки
        path.lineTo(x0 + w, y0)
        path.lineTo(x0 + w, y0 + h)
        path.lineTo(x0, y0 + h)
        path.closeSubpath()
        p.drawPath(path)

    # ─── Интерактивность ───

    def _node_at(self, pos) -> NetworkNode:
        for n in reversed(self.nodes):
            dx = pos.x() - n.x
            dy = pos.y() - n.y
            if dx * dx + dy * dy <= (n.radius + 6) ** 2:
                return n
        return None

    def _block_at(self, pos) -> LogicalBlock:
        for b in reversed(self.blocks):
            if b.x <= pos.x() <= b.x + b.w and b.y <= pos.y() <= b.y + b.h:
                return b
        return None

    def _block_resize_handle(self, pos, block: LogicalBlock) -> bool:
        """Проверить попадание в маркер ресайза."""
        rx = block.x + block.w
        ry = block.y + block.h
        return (rx - 16 <= pos.x() <= rx) and (ry - 16 <= pos.y() <= ry)

    def _deselect_all(self):
        for n in self.nodes:
            n.selected = False
        for b in self.blocks:
            b.selected = False
        self._selected_node = None

    def mousePressEvent(self, event: QMouseEvent):
        pos = event.position()

        if event.button() == Qt.MouseButton.LeftButton:
            # Режим соединения
            if self._connecting_from:
                target = self._node_at(pos)
                if target and target is not self._connecting_from:
                    # Проверить что такой связи ещё нет
                    exists = any(
                        (e.source is self._connecting_from and e.target is target) or
                        (e.source is target and e.target is self._connecting_from)
                        for e in self.edges
                    )
                    if not exists:
                        self.edges.append(NetworkEdge(self._connecting_from, target))
                self._connecting_from = None
                self.update()
                return

            # Обычный клик
            self._deselect_all()
            node = self._node_at(pos)
            if node:
                self._dragged_node = node
                node.dragging = True
                node.selected = True
                self._selected_node = node
                self._mouse_offset = QPointF(pos.x() - node.x, pos.y() - node.y)
                if node.server_data:
                    self.node_clicked.emit(node.server_data)
                self.update()
                return

            # Проверить блоки
            block = self._block_at(pos)
            if block:
                block.selected = True
                if self._block_resize_handle(pos, block):
                    self._resizing_block = block
                    block.resizing = True
                else:
                    self._dragged_block = block
                    block.dragging = True
                    self._mouse_offset = QPointF(pos.x() - block.x, pos.y() - block.y)
                self.update()
                return

            self.update()

        elif event.button() == Qt.MouseButton.RightButton:
            node = self._node_at(pos)
            if node:
                self._show_node_context_menu(event, node)
                return
            block = self._block_at(pos)
            if block:
                self._show_block_context_menu(event, block)
                return

    def mouseMoveEvent(self, event: QMouseEvent):
        pos = event.position()

        if self._dragged_node:
            self._dragged_node.x = pos.x() - self._mouse_offset.x()
            self._dragged_node.y = pos.y() - self._mouse_offset.y()
            self.update()
        elif self._dragged_block:
            self._dragged_block.x = pos.x() - self._mouse_offset.x()
            self._dragged_block.y = pos.y() - self._mouse_offset.y()
            self.update()
        elif self._resizing_block:
            b = self._resizing_block
            b.w = max(120, pos.x() - b.x)
            b.h = max(80, pos.y() - b.y)
            self.update()
        else:
            node = self._node_at(pos)
            if node != self._hover_node:
                self._hover_node = node
                if node:
                    tip = node.label
                    if node.sublabel:
                        tip += f"\n{node.sublabel}"
                    if node.is_alive is True:
                        tip += "\nСтатус: Онлайн"
                    elif node.is_alive is False:
                        tip += "\nСтатус: Оффлайн"
                    ntype = NODE_TYPES.get(node.node_type, {}).get("label", "")
                    if ntype:
                        tip += f"\nТип: {ntype}"
                    QToolTip.showText(event.globalPosition().toPoint(), tip, self)
                else:
                    QToolTip.hideText()
                self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._dragged_node:
            self._dragged_node.dragging = False
            self._dragged_node = None
        if self._dragged_block:
            self._dragged_block.dragging = False
            self._dragged_block = None
        if self._resizing_block:
            self._resizing_block.resizing = False
            self._resizing_block = None

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        if self.nodes:
            self._restart_sim()

    # ─── Контекстные меню ───

    def _show_node_context_menu(self, event: QMouseEvent, node: NetworkNode):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #2b2b2b;
                border: 1px solid #4a4a4a;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 20px;
                border-radius: 4px;
                margin: 1px 4px;
                color: #e5e5e5;
            }
            QMenu::item:selected {
                background-color: #0A84FF;
                color: #ffffff;
            }
        """)

        connect_act = menu.addAction("Соединить с...")
        rename_act = menu.addAction("Переименовать")
        menu.addSeparator()

        delete_act = None
        if node.node_type != "center":
            delete_act = menu.addAction("Удалить")

        action = menu.exec(event.globalPosition().toPoint())
        if action == connect_act:
            self._connecting_from = node
            node.selected = True
            self.update()
        elif action == rename_act:
            text, ok = QInputDialog.getText(
                self, "Переименовать", "Новое название:", text=node.label
            )
            if ok and text.strip():
                node.label = text.strip()
                self.update()
        elif action == delete_act and delete_act:
            self._selected_node = node
            self.delete_selected()

    def _show_block_context_menu(self, event: QMouseEvent, block: LogicalBlock):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #2b2b2b;
                border: 1px solid #4a4a4a;
                border-radius: 8px; padding: 4px;
            }
            QMenu::item {
                padding: 6px 20px; border-radius: 4px;
                margin: 1px 4px; color: #e5e5e5;
            }
            QMenu::item:selected {
                background-color: #0A84FF; color: #ffffff;
            }
        """)

        rename_act = menu.addAction("Переименовать")
        color_act = menu.addAction("Изменить цвет")
        menu.addSeparator()
        delete_act = menu.addAction("Удалить блок")

        action = menu.exec(event.globalPosition().toPoint())
        if action == rename_act:
            text, ok = QInputDialog.getText(
                self, "Переименовать блок", "Название:", text=block.label
            )
            if ok and text.strip():
                block.label = text.strip()
                self.update()
        elif action == color_act:
            color = QColorDialog.getColor(QColor(block.color), self)
            if color.isValid():
                block.color = color.name()
                self.update()
        elif action == delete_act:
            block.selected = True
            self.delete_selected()


# ─────────────────── Виджет-обёртка ───────────────────

class NetworkMapWidget(QWidget):
    """Виджет карты сети — glassmorphism, с панелью инструментов."""

    server_selected = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Заголовок + кнопки управления
        header = QHBoxLayout()
        header.setSpacing(10)

        title = QLabel("Карта сети")
        title.setStyleSheet(
            "font-size: 22px; font-weight: bold; color: #ffffff; background: transparent;"
        )
        header.addWidget(title)
        header.addStretch()

        # Кнопка добавления элемента
        add_node_btn = QPushButton("+ Элемент")
        add_node_btn.setObjectName("btnPrimary")
        add_node_btn.setToolTip("Добавить элемент на карту (сервер, коммутатор, роутер...)")
        add_node_btn.clicked.connect(self._add_node)
        header.addWidget(add_node_btn)

        # Кнопка добавления логического блока
        add_block_btn = QPushButton("+ Блок")
        add_block_btn.setObjectName("btnSuccess")
        add_block_btn.setToolTip("Создать логический блок для группировки элементов")
        add_block_btn.clicked.connect(self._add_block)
        header.addWidget(add_block_btn)

        # Кнопка удаления
        delete_btn = QPushButton("Удалить")
        delete_btn.setObjectName("btnDanger")
        delete_btn.setToolTip("Удалить выбранный элемент или блок")
        delete_btn.clicked.connect(self._delete_selected)
        header.addWidget(delete_btn)

        # Обновить из БД
        refresh_btn = QPushButton("Обновить")
        refresh_btn.setToolTip("Обновить карту из базы данных")
        refresh_btn.clicked.connect(self.refresh)
        header.addWidget(refresh_btn)

        layout.addLayout(header)

        # Легенда
        legend = QHBoxLayout()
        legend.setSpacing(14)
        legend_items = [
            ("#30D158", "Онлайн"), ("#FF453A", "Оффлайн"),
            ("#6e6e6e", "Неизвестно"), ("#0A84FF", "Центр"),
            ("#FF9F0A", "Коммутатор"), ("#BF5AF2", "Облако"),
        ]
        for color, text in legend_items:
            lbl = QLabel(f"● {text}")
            lbl.setStyleSheet(f"color: {color}; font-size: 11px; background: transparent;")
            legend.addWidget(lbl)
        legend.addStretch()

        hint = QLabel("ЛКМ: перетащить · ПКМ: меню · Соединить: ПКМ → Соединить с...")
        hint.setStyleSheet("color: #6e6e6e; font-size: 10px; background: transparent;")
        legend.addWidget(hint)

        layout.addLayout(legend)

        # Canvas
        self.canvas = NetworkMapCanvas()
        self.canvas.node_clicked.connect(self.server_selected.emit)
        layout.addWidget(self.canvas, 1)

    def _add_node(self):
        dialog = AddElementDialog(self, "node")
        if dialog.exec():
            data = dialog.get_data()
            self.canvas.add_manual_node(
                data["name"], data["node_type"],
                data.get("sublabel", ""), data.get("color")
            )

    def _add_block(self):
        dialog = AddElementDialog(self, "block")
        if dialog.exec():
            data = dialog.get_data()
            self.canvas.add_logical_block(data["name"], data.get("color"))

    def _delete_selected(self):
        if not self.canvas.delete_selected():
            QMessageBox.information(
                self, "Удаление",
                "Сначала выберите элемент или блок кликом."
            )

    def refresh(self):
        """Построить карту из данных БД + сохранить ручные элементы."""
        # Сохраняем ручные элементы и блоки
        manual_nodes = [n for n in self.canvas.nodes if n.is_manual]
        manual_edges = [e for e in self.canvas.edges
                        if e.source.is_manual or e.target.is_manual]
        blocks = self.canvas.blocks[:]

        nodes = []
        edges = []

        center = NetworkNode("center", "Сканер", "", "center")
        nodes.append(center)

        groups = db.get_servers_by_group()
        for group_name, servers in groups.items():
            group_node = NetworkNode(
                f"group_{group_name}", group_name,
                f"{len(servers)} серв.", "group", group_name
            )
            nodes.append(group_node)
            edges.append(NetworkEdge(center, group_node))

            for srv in servers:
                last_scan = db.get_last_scan_result(srv['id'])
                is_alive = last_scan['is_alive'] if last_scan else None

                srv_node = NetworkNode(
                    f"srv_{srv['id']}", srv['name'], srv['ip_address'],
                    "server", group_name, is_alive, srv
                )
                nodes.append(srv_node)
                edges.append(NetworkEdge(group_node, srv_node))

        # Добавляем обратно ручные элементы
        nodes.extend(manual_nodes)
        edges.extend(manual_edges)

        self.canvas.blocks = blocks
        self.canvas.set_data(nodes, edges)
