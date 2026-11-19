"""Modernes, abgerundetes Theme für die Qt-Oberfläche.

Erkennt automatisch, ob das Betriebssystem im Hell- oder Dunkelmodus läuft,
und wählt die passende Palette. Wird anwendungsweit gesetzt, damit die App auf
allen Plattformen einheitlich aussieht statt im nativen Windows-Look.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

# Akzent-/Statusfarben: in beiden Themes gleich (passend zur Splash-Pixelart).
ACCENT = "#7aa2f7"
ACCENT_HOVER = "#8fb3ff"
ACCENT_PRESSED = "#5678c2"
GREEN = "#9ece6a"
DANGER = "#f7768e"
ON_ACCENT = "#10131a"  # Textfarbe auf dem Akzent (gut lesbar in beiden Themes)


@dataclass(frozen=True)
class Theme:
    """Eine Farbpalette für einen Modus (hell oder dunkel)."""

    bg: str
    surface: str
    surface_2: str
    surface_hover: str
    border: str
    border_soft: str
    text: str
    text_dim: str
    is_dark: bool


DARK = Theme(
    bg="#181a21",
    surface="#1f2430",
    surface_2="#272d3b",
    surface_hover="#2d3446",
    border="#3a4052",
    border_soft="#2a2f3b",
    text="#eceff4",
    text_dim="#9aa4bc",
    is_dark=True,
)

LIGHT = Theme(
    bg="#f4f6fb",
    surface="#ffffff",
    surface_2="#eef1f7",
    surface_hover="#e4e9f2",
    border="#cfd6e4",
    border_soft="#dde2ec",
    text="#1c2230",
    text_dim="#5a6378",
    is_dark=False,
)


def _stylesheet(t: Theme) -> str:
    return f"""
* {{
    font-family: "Segoe UI", "Ubuntu", "Noto Sans", sans-serif;
    font-size: 14px;
    color: {t.text};
}}

QMainWindow, QWidget#central {{
    background-color: {t.bg};
}}

/* Karten/Flächen mit runden Ecken */
QListWidget {{
    background-color: {t.surface};
    border: 1px solid {t.border};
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
    color: {ON_ACCENT};
}}
QListWidget::item:alternate {{
    background-color: {t.surface_2};
}}

/* Schaltflächen */
QPushButton {{
    background-color: {t.surface_2};
    border: 1px solid {t.border};
    border-radius: 10px;
    padding: 9px 16px;
    color: {t.text};
}}
QPushButton:hover {{
    border-color: {ACCENT};
    background-color: {t.surface_hover};
}}
QPushButton:pressed {{
    background-color: {t.surface};
}}
QPushButton:disabled {{
    color: {t.text_dim};
    background-color: {t.surface};
    border-color: {t.border_soft};
}}

/* Primär-Button (Konvertieren) */
QPushButton#primary {{
    background-color: {ACCENT};
    border: none;
    color: {ON_ACCENT};
    font-weight: 600;
}}
QPushButton#primary:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton#primary:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton#primary:disabled {{
    background-color: {t.surface_2};
    color: {t.text_dim};
}}

/* Abbrechen-Button */
QPushButton#danger:hover {{
    border-color: {DANGER};
}}

/* Eingabefeld */
QLineEdit {{
    background-color: {t.surface};
    border: 1px solid {t.border};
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
    border: 1px solid {t.border};
    background-color: {t.surface};
}}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
}}

/* Fortschrittsbalken */
QProgressBar {{
    background-color: {t.surface};
    border: 1px solid {t.border};
    border-radius: 10px;
    height: 20px;
    text-align: center;
    color: {t.text};
}}
QProgressBar::chunk {{
    background-color: {GREEN};
    border-radius: 9px;
    margin: 1px;
}}

QLabel#hint {{ color: {t.text_dim}; }}
QLabel#status {{ color: {t.text_dim}; padding: 2px; }}

/* Dialoge/Messageboxen */
QMessageBox, QDialog {{
    background-color: {t.bg};
}}

/* Scrollbars dezent und rund */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {t.border};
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


def detect_dark_mode(app: QApplication) -> bool:
    """Erkennt, ob das System im Dunkelmodus läuft.

    Nutzt bevorzugt die Qt-Farbschema-Information (PySide6 >= 6.5). Fällt auf
    einen Helligkeitsvergleich der aktuellen Fensterfarbe zurück, falls die
    API nicht verfügbar ist.
    """
    try:
        scheme = app.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False
    except (AttributeError, TypeError):
        pass

    # Fallback: Helligkeit der Fensterfarbe bewerten.
    window = app.palette().color(QPalette.ColorRole.Window)
    luminance = 0.299 * window.red() + 0.587 * window.green() + 0.114 * window.blue()
    return luminance < 128


def current_theme(app: QApplication) -> Theme:
    """Liefert die zum Systemmodus passende Palette."""
    return DARK if detect_dark_mode(app) else LIGHT


def apply_theme(app: QApplication, theme: Theme | None = None) -> Theme:
    """Setzt Fusion-Stil + Palette + Stylesheet passend zum System.

    Returns:
        Das tatsächlich angewendete :class:`Theme`.
    """
    app.setStyle("Fusion")
    t = theme or current_theme(app)

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(t.bg))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(t.text))
    palette.setColor(QPalette.ColorRole.Base, QColor(t.surface))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(t.surface_2))
    palette.setColor(QPalette.ColorRole.Text, QColor(t.text))
    palette.setColor(QPalette.ColorRole.Button, QColor(t.surface_2))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(t.text))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(ON_ACCENT))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(t.surface_2))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(t.text))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(t.text_dim))
    app.setPalette(palette)

    app.setStyleSheet(_stylesheet(t))
    return t
