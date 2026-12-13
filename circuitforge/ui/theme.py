"""Colors and stylesheet, matching the other Forge apps."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

BG = "#111215"
SURFACE = "#17191d"
CARD = "#1d2025"
CARD_HOVER = "#23272e"
BORDER = "#2a2e36"
TEXT = "#eceef2"
MUTED = "#8f96a3"
FAINT = "#5d6470"
ACCENT = "#f2c14e"
ACCENT_HOVER = "#f7d273"
ACCENT_TEXT = "#1d1503"
GOOD = "#3ecf8e"
WARN = "#ffb84d"
BAD = "#ff6b6b"
CANVAS = "#0d0e11"
GRID = "#1a1c21"
WIRE_OFF = "#4a505c"
WIRE_ON = "#f2c14e"

STYLESHEET = f"""
* {{ color: {TEXT}; }}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#body, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {BG}; border: none; }}
QToolTip {{ background: {CARD}; color: {TEXT}; border: 1px solid {BORDER}; padding: 4px 6px; }}

QFrame#header {{ background: {BG}; border-bottom: 1px solid {BORDER}; }}
QLabel#title {{ font-size: 18px; font-weight: 700; letter-spacing: 0.3px; }}
QLabel#h2 {{ font-size: 16px; font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#faint {{ color: {FAINT}; }}
QLabel#section {{ color: {MUTED}; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
QLabel#big {{ font-size: 22px; font-weight: 700; }}
QLabel#good {{ color: {GOOD}; font-weight: 600; }}
QLabel#bad {{ color: {BAD}; font-weight: 600; }}
QLabel#warn {{ color: {WARN}; font-weight: 600; }}

QLineEdit, QSpinBox, QPlainTextEdit {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 6px 9px; selection-background-color: {ACCENT}; selection-color: {ACCENT_TEXT};
}}
QLineEdit:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border-color: {ACCENT}; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 16px; border: none; background: transparent; }}

QPushButton, QToolButton {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 6px 12px; font-weight: 600;
}}
QPushButton:hover, QToolButton:hover {{ background: {CARD_HOVER}; border-color: #3a404b; }}
QPushButton:pressed, QToolButton:pressed {{ background: {SURFACE}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {FAINT}; border-color: {BORDER}; background: {SURFACE}; }}
QPushButton:checked, QToolButton:checked {{ background: #2d2716; border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: {ACCENT_TEXT}; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#danger {{ color: {BAD}; }}
QPushButton#danger:hover {{ border-color: {BAD}; }}
QPushButton#link {{ background: transparent; border: none; color: {MUTED}; padding: 4px 6px; }}
QPushButton#link:hover {{ color: {TEXT}; }}
QToolButton::menu-indicator {{ image: none; width: 0; }}

QPushButton#tab {{
    background: transparent; border: none; border-radius: 0; color: {MUTED};
    padding: 8px 2px; margin-right: 18px; border-bottom: 2px solid transparent;
}}
QPushButton#tab:hover {{ color: {TEXT}; }}
QPushButton#tab:checked {{ color: {TEXT}; background: transparent; border-bottom: 2px solid {ACCENT}; }}

QPushButton#chipButton {{ border-radius: 14px; padding: 5px 12px; font-weight: 600; color: {MUTED}; }}
QPushButton#chipButton:checked {{ color: {ACCENT_TEXT}; background: {ACCENT}; border-color: {ACCENT}; }}

QFrame#card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#card:hover {{ background: {CARD_HOVER}; border-color: #363b45; }}
QFrame#card[selected="true"] {{ border: 1px solid {ACCENT}; }}
QFrame#panel {{ background: {SURFACE}; border: none; }}
QFrame#panelLeft {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
QFrame#panelRight {{ background: {SURFACE}; border-left: 1px solid {BORDER}; }}
QFrame#panelRight QScrollArea, QFrame#panelRight QScrollArea > QWidget > QWidget {{ background: {SURFACE}; }}
QFrame#toolbar {{ background: {BG}; border-bottom: 1px solid {BORDER}; }}
QFrame#statusbar {{ background: {SURFACE}; border-top: 1px solid {BORDER}; }}
QFrame#stat {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#warnBox {{ background: #2a2210; border: 1px solid #5c4a17; border-radius: 8px; }}
QFrame#sep {{ background: {BORDER}; max-width: 1px; min-width: 1px; }}

QLabel#chip {{ border-radius: 9px; padding: 2px 9px; font-size: 11px; font-weight: 700; }}

QTreeWidget, QListWidget, QTableWidget {{
    background: {SURFACE}; border: none; outline: none; alternate-background-color: {CARD};
    gridline-color: {BORDER};
}}
QTreeWidget::item, QListWidget::item {{ padding: 4px 2px; border-radius: 6px; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {CARD_HOVER}; }}
QTreeWidget::item:selected, QListWidget::item:selected, QTableWidget::item:selected {{ background: #2d2716; color: {TEXT}; }}
QHeaderView::section {{ background: {BG}; color: {MUTED}; border: none; border-bottom: 1px solid {BORDER};
    padding: 6px 8px; font-weight: 700; }}
QTableWidget::item {{ padding: 4px 8px; }}

QProgressBar {{ background: {BG}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}

QTextBrowser {{ background: transparent; border: none; }}
QSplitter::handle {{ background: {BORDER}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2e333c; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2e333c; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; width: 0; background: none; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid #454b57; background: {SURFACE}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QComboBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 5px 10px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER}; selection-background-color: #2d2716; }}
QMenu {{ background: {CARD}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {CARD_HOVER}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 6px; }}
QMessageBox {{ background: {SURFACE}; }}
"""


def chip_style(color: str) -> str:
    c = QColor(color)
    return (f"background: rgba({c.red()},{c.green()},{c.blue()},40); color: {color}; "
            f"border: 1px solid rgba({c.red()},{c.green()},{c.blue()},90);")


def draw_logo(p: QPainter, size: float) -> None:
    """The CircuitForge mark: a lightning bolt over a circuit trace on a dark tile."""
    p.setRenderHint(QPainter.Antialiasing)
    rect = QRectF(0, 0, size, size)
    tile = QPainterPath()
    tile.addRoundedRect(rect, size * 0.22, size * 0.22)
    g = QLinearGradient(0, 0, size, size)
    g.setColorAt(0, QColor("#2a2418"))
    g.setColorAt(1, QColor("#14120d"))
    p.fillPath(tile, g)
    p.setPen(QPen(QColor("#3b331f"), size * 0.02))
    p.drawPath(tile)

    s = size / 100.0
    trace = QPen(QColor("#6b5a2e"), 4.5 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(trace)
    p.drawPolyline([QPointF(14 * s, 70 * s), QPointF(30 * s, 70 * s), QPointF(38 * s, 78 * s), QPointF(86 * s, 78 * s)])
    p.drawPolyline([QPointF(14 * s, 30 * s), QPointF(26 * s, 30 * s), QPointF(34 * s, 22 * s), QPointF(62 * s, 22 * s)])
    p.setBrush(QColor("#6b5a2e"))
    p.setPen(Qt.NoPen)
    for x, y in ((14, 70), (86, 78), (14, 30), (62, 22)):
        p.drawEllipse(QPointF(x * s, y * s), 5 * s, 5 * s)

    bolt = QPainterPath()
    pts = [(58, 12), (28, 56), (48, 56), (40, 88), (74, 40), (53, 40), (64, 12)]
    bolt.moveTo(pts[0][0] * s, pts[0][1] * s)
    for x, y in pts[1:]:
        bolt.lineTo(x * s, y * s)
    bolt.closeSubpath()
    bg = QLinearGradient(0, 10 * s, 0, 90 * s)
    bg.setColorAt(0, QColor("#ffe08a"))
    bg.setColorAt(1, QColor(ACCENT))
    p.fillPath(bolt, bg)
    p.setPen(QPen(QColor("#1d1503"), 2.2 * s, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(bolt)


def logo_pixmap(size: int, dpr: float = 2.0) -> QPixmap:
    px = QPixmap(int(size * dpr), int(size * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.transparent)
    p = QPainter(px)
    draw_logo(p, size)
    p.end()
    return px


def app_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(logo_pixmap(s, 1.0))
    return icon
