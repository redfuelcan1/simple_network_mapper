"""
Вспомогательные эффекты для виджетов (macOS-стиль: мягкие тени).
"""

from PySide6.QtWidgets import QWidget, QGraphicsDropShadowEffect, QFrame
from PySide6.QtGui import QColor


def apply_card_shadow(widget: QWidget, blur: int = 16, alpha: int = 80):
    """Мягкая тень под карточкой (macOS-стиль)."""
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setColor(QColor(0, 0, 0, alpha))
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, 2)
    widget.setGraphicsEffect(shadow)


def apply_glow(widget: QWidget, color: str = "#0A84FF",
               blur: int = 20, alpha: int = 50):
    """Мягкое свечение вокруг виджета."""
    glow = QGraphicsDropShadowEffect(widget)
    c = QColor(color)
    c.setAlpha(alpha)
    glow.setColor(c)
    glow.setBlurRadius(blur)
    glow.setOffset(0, 0)
    widget.setGraphicsEffect(glow)
