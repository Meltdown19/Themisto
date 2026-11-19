"""Modernes, abgerundetes Dark-Theme für die Qt-Oberfläche.

Wird als anwendungsweites Stylesheet gesetzt, damit die App auf allen
Plattformen gleich aussieht und nicht den nativen Windows-Look verwendet.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# Farbpalette (gleiche Töne wie die Splash-Pixelart).
BG = "#181a21"
SURFACE = "#1f2430"
SURFACE_2 = "#272d3b"
BORDER = "#3a4052"
TEXT = "#eceff4"
TEXT_DIM = "#9aa4bc"
ACCENT = "#7aa2f7"
ACCENT_HOVER = "#8fb3ff"
ACCENT_PRESSED = "#5678c2"
GREEN = "#9ece6a"
DANGER = "#f7768e"

STYLESHEET = f"""
* {{
    font-family: "Segoe UI", "Ubuntu", "Noto Sans", sans-serif;
    font-size: 14px;
    color: {TEXT};
}}

QMainWindow, QWidget#central {{
    background-color: {BG};
}}

/* Karten/Flächen mit runden Ecken */
QListWidget {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 6px;
    outline: none;
}}
QListWidget::item {{
    padding: 7px 10px;
    border-radius: 8px;
    margin: 1px 0;
}}
QListWidget::item:selected {{
    background-color: {ACCENT};
    color: #10131a;
}}
QListWidget::item:alternate {{
    background-color: {SURFACE_2};
}}

/* Schaltflächen */
QPushButton {{
    background-color: {SURFACE_2};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 9px 16px;
    color: {TEXT};
}}
QPushButton:hover {{
    border-color: {ACCENT};
    background-color: #2d3446;
}}
QPushButton:pressed {{
    background-color: #20252f;
}}
QPushButton:disabled {{
    color: {TEXT_DIM};
    background-color: #20232c;
    border-color: #2a2f3b;
}}

/* Primär-Button (Konvertieren) */
QPushButton#primary {{
    background-color: {ACCENT};
    border: none;
    color: #10131a;
    font-weight: 600;
}}
QPushButton#primary:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton#primary:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton#primary:disabled {{
    background-color: #39415a;
    color: {TEXT_DIM};
}}

/* Abbrechen-Button */
QPushButton#danger:hover {{
    border-color: {DANGER};
}}

/* Eingabefeld */
QLineEdit {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px 12px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus {{
    border-color: {ACCENT};
}}

/* Checkboxen */
QCheckBox {{
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid {BORDER};
    background-color: {SURFACE};
}}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
}}

/* Fortschrittsbalken */
QProgressBar {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    height: 20px;
    text-align: center;
    color: {TEXT};
}}
QProgressBar::chunk {{
    background-color: {GREEN};
    border-radius: 9px;
    margin: 1px;
}}

QLabel#hint {{
    color: {TEXT_DIM};
}}
QLabel#status {{
    color: {TEXT_DIM};
    padding: 2px;
}}

/* Scrollbars dezent und rund */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 5px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {ACCENT};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
"""


def apply_theme(app: QApplication) -> None:
    """Setzt Fusion-Stil + dunkle Palette + Stylesheet anwendungsweit."""
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(SURFACE_2))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(SURFACE_2))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#10131a"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(SURFACE_2))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    app.setPalette(palette)

    app.setStyleSheet(STYLESHEET)
