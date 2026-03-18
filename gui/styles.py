"""
Тема в стиле macOS Dark Mode.
Тёплые серые тона, мягкие тени, минимальные рамки,
системный акцент — синий (#0A84FF). Без белого фона.
"""

# ─── Палитра macOS Dark ───
BG_WINDOW   = "#1e1e1e"     # фон окна
BG_SIDEBAR  = "#2b2b2b"     # sidebar
BG_CARD     = "#2b2b2b"     # карточки / панели
BG_CARD_ALT = "#323232"     # alternate row
BG_INPUT    = "#3a3a3a"     # поля ввода
BG_HOVER    = "#3a3a3a"     # hover
BG_SELECTED = "#0A84FF"     # выделение (macOS blue)

BORDER      = "#3d3d3d"     # рамки
BORDER_FOCUS = "#0A84FF"    # фокус

ACCENT      = "#0A84FF"     # macOS blue
GREEN       = "#30D158"     # macOS green
RED         = "#FF453A"     # macOS red
ORANGE      = "#FF9F0A"     # macOS orange
PURPLE      = "#BF5AF2"     # macOS purple
CYAN        = "#64D2FF"     # macOS cyan

TEXT        = "#e5e5e5"     # основной текст
TEXT_SEC    = "#9a9a9a"     # вторичный текст
TEXT_DIM    = "#6e6e6e"     # третичный

DARK_THEME = """
/* ===== Global ===== */
QMainWindow {
    background-color: #1e1e1e;
}

QWidget {
    background-color: #1e1e1e;
    color: #e5e5e5;
    font-family: -apple-system, 'SF Pro Text', 'Segoe UI', 'Helvetica Neue', sans-serif;
    font-size: 13px;
}

/* ===== Sidebar ===== */
#sidebar {
    background-color: #2b2b2b;
    border-right: 1px solid #3d3d3d;
}

#sidebar QPushButton {
    background-color: transparent;
    color: #9a9a9a;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    text-align: left;
    font-size: 13px;
    margin: 1px 8px;
}

#sidebar QPushButton:hover {
    background-color: #3a3a3a;
    color: #e5e5e5;
}

#sidebar QPushButton:checked, #sidebar QPushButton[active="true"] {
    background-color: rgba(10, 132, 255, 0.2);
    color: #0A84FF;
    font-weight: 600;
}

/* ===== Cards / Panels ===== */
.card, #statCard, #glassCard {
    background-color: #2b2b2b;
    border: 1px solid #3d3d3d;
    border-radius: 10px;
    padding: 14px;
}

.card:hover, #statCard:hover, #glassCard:hover {
    border-color: #4a4a4a;
}

.card-title {
    color: #9a9a9a;
    font-size: 11px;
    text-transform: uppercase;
}

.card-value {
    color: #e5e5e5;
    font-size: 28px;
    font-weight: bold;
}

/* ===== Tables ===== */
QTableWidget, QTableView {
    background-color: #2b2b2b;
    alternate-background-color: #323232;
    border: 1px solid #3d3d3d;
    border-radius: 8px;
    gridline-color: #3d3d3d;
    selection-background-color: rgba(10, 132, 255, 0.3);
    selection-color: #e5e5e5;
    color: #e5e5e5;
}

QTableWidget::item, QTableView::item {
    padding: 6px 8px;
    border-bottom: 1px solid #333333;
}

QHeaderView::section {
    background-color: #262626;
    color: #9a9a9a;
    padding: 6px 10px;
    border: none;
    border-bottom: 1px solid #3d3d3d;
    font-weight: 600;
    font-size: 11px;
}

/* ===== Buttons ===== */
QPushButton {
    background-color: #3a3a3a;
    color: #e5e5e5;
    border: 1px solid #4a4a4a;
    border-radius: 6px;
    padding: 6px 16px;
    font-weight: 500;
    font-size: 13px;
}

QPushButton:hover {
    background-color: #444444;
    border-color: #555555;
}

QPushButton:pressed {
    background-color: #333333;
}

QPushButton:disabled {
    background-color: #2b2b2b;
    color: #555555;
    border-color: #3a3a3a;
}

#btnPrimary {
    background-color: #0A84FF;
    color: #ffffff;
    border: none;
}

#btnPrimary:hover {
    background-color: #409CFF;
}

#btnPrimary:pressed {
    background-color: #0071E3;
}

#btnDanger {
    background-color: #FF453A;
    color: #ffffff;
    border: none;
}

#btnDanger:hover {
    background-color: #FF6961;
}

#btnSuccess {
    background-color: #30D158;
    color: #ffffff;
    border: none;
}

#btnSuccess:hover {
    background-color: #4ADE80;
}

/* ===== Inputs ===== */
QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
    background-color: #3a3a3a;
    color: #e5e5e5;
    border: 1px solid #4a4a4a;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    selection-background-color: rgba(10, 132, 255, 0.4);
}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus {
    border-color: #0A84FF;
}

QComboBox::drop-down {
    border: none;
    width: 28px;
}

QComboBox QAbstractItemView {
    background-color: #2b2b2b;
    border: 1px solid #4a4a4a;
    selection-background-color: rgba(10, 132, 255, 0.3);
    selection-color: #e5e5e5;
    border-radius: 6px;
    color: #e5e5e5;
}

/* ===== ScrollBars (macOS thin) ===== */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    border-radius: 4px;
    margin: 4px 1px;
}

QScrollBar::handle:vertical {
    background: #555555;
    border-radius: 4px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background: #777777;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    border-radius: 4px;
    margin: 1px 4px;
}

QScrollBar::handle:horizontal {
    background: #555555;
    border-radius: 4px;
    min-width: 30px;
}

QScrollBar::handle:horizontal:hover {
    background: #777777;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* ===== ProgressBar ===== */
QProgressBar {
    background-color: #3a3a3a;
    border: none;
    border-radius: 4px;
    height: 6px;
    text-align: center;
    color: transparent;
}

QProgressBar::chunk {
    background-color: #0A84FF;
    border-radius: 4px;
}

/* ===== Tab Widget ===== */
QTabWidget::pane {
    background-color: #2b2b2b;
    border: 1px solid #3d3d3d;
    border-radius: 8px;
    margin-top: -1px;
}

QTabBar::tab {
    background-color: transparent;
    color: #9a9a9a;
    padding: 8px 18px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 500;
}

QTabBar::tab:selected {
    color: #0A84FF;
    border-bottom-color: #0A84FF;
}

QTabBar::tab:hover:!selected {
    color: #e5e5e5;
}

/* ===== GroupBox ===== */
QGroupBox {
    background-color: #2b2b2b;
    border: 1px solid #3d3d3d;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 16px;
    font-weight: bold;
}

QGroupBox::title {
    color: #0A84FF;
    subcontrol-origin: margin;
    padding: 4px 10px;
}

/* ===== Labels ===== */
QLabel {
    color: #e5e5e5;
    background: transparent;
}

QLabel[status="online"] {
    color: #30D158;
    font-weight: bold;
}

QLabel[status="offline"] {
    color: #FF453A;
    font-weight: bold;
}

/* ===== Splitter ===== */
QSplitter::handle {
    background-color: #3d3d3d;
    width: 1px;
}

/* ===== StatusBar ===== */
QStatusBar {
    background-color: #262626;
    color: #9a9a9a;
    border-top: 1px solid #3d3d3d;
    font-size: 12px;
}

/* ===== ToolTip ===== */
QToolTip {
    background-color: #3a3a3a;
    color: #e5e5e5;
    border: 1px solid #4a4a4a;
    border-radius: 6px;
    padding: 6px 10px;
}

/* ===== Dialog ===== */
QDialog {
    background-color: #1e1e1e;
}

/* ===== TreeWidget ===== */
QTreeWidget {
    background-color: #2b2b2b;
    border: 1px solid #3d3d3d;
    border-radius: 8px;
    alternate-background-color: #323232;
    color: #e5e5e5;
}

QTreeWidget::item {
    padding: 5px;
    border-bottom: 1px solid #333333;
}

QTreeWidget::item:selected {
    background-color: rgba(10, 132, 255, 0.25);
    color: #e5e5e5;
}

QTreeWidget::item:hover {
    background-color: #3a3a3a;
}

QTreeWidget::branch:has-children:!has-siblings:closed,
QTreeWidget::branch:closed:has-children:has-siblings {
    image: none;
    border-image: none;
}

/* ===== MessageBox ===== */
QMessageBox {
    background-color: #1e1e1e;
}

QMessageBox QLabel {
    color: #e5e5e5;
}

/* ===== Menu ===== */
QMenu {
    background-color: #2b2b2b;
    border: 1px solid #4a4a4a;
    border-radius: 8px;
    padding: 4px;
    color: #e5e5e5;
}

QMenu::item {
    padding: 6px 20px;
    border-radius: 4px;
    margin: 1px 4px;
}

QMenu::item:selected {
    background-color: #0A84FF;
    color: #ffffff;
}

QMenu::separator {
    height: 1px;
    background-color: #3d3d3d;
    margin: 4px 8px;
}

/* ===== Frame fallback ===== */
QFrame {
    color: #e5e5e5;
}

/* ===== ScrollArea ===== */
QScrollArea {
    background-color: #1e1e1e;
    border: none;
}
"""
