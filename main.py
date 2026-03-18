#!/usr/bin/env python3
"""
Network Mapper — приложение для мониторинга серверов.

Точка входа. Инициализирует БД и запускает GUI.
"""

import sys
import os

# Добавляем корневую директорию проекта в путь
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from db.database import init_db
from gui.main_window import MainWindow


def main():
    # Инициализация базы данных
    init_db()

    # Создание приложения
    app = QApplication(sys.argv)

    # Шрифт по умолчанию
    font = QFont("Segoe UI", 13)
    app.setFont(font)

    # Атрибут для High DPI экранов
    app.setStyle("Fusion")

    # Главное окно
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
