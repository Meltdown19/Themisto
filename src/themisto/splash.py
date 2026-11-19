"""Ladescreen (Splash) mit Pixelart, Version und Feature-Beschreibung."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtGui import QColor

from . import __version__
from .resources import splash_image
from .style import ACCENT, GREEN, Theme, DARK


class SplashScreen(QWidget):
    """Rahmenloser, abgerundeter Ladescreen.

    Zeigt die Pixelart, Programmname + Version und eine kurze Beschreibung der
    Funktionen. Schließt sich automatisch und ruft dann ``on_finished`` auf.
    """

    def __init__(self, on_finished, duration_ms: int = 5000, theme: Theme | None = None) -> None:
        super().__init__()
        self._on_finished = on_finished
        t = theme or DARK

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.SplashScreen
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Abgerundete Karte als Inhalt
        card = QFrame(self)
        card.setObjectName("splashCard")
        card.setStyleSheet(
            f"""
            QFrame#splashCard {{
                background-color: {t.surface};
                border: 1px solid {t.border};
                border-radius: 18px;
            }}
            QLabel#title {{ font-size: 30px; font-weight: 700; color: {t.text}; }}
            QLabel#version {{ font-size: 13px; color: {ACCENT}; font-weight: 600; }}
            QLabel#desc {{ font-size: 14px; color: {t.text_dim}; }}
            QLabel#loading {{ font-size: 12px; color: {GREEN}; }}
            """
        )

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 120 if t.is_dark else 70))
        card.setGraphicsEffect(shadow)

        inner = QVBoxLayout(card)
        inner.setContentsMargins(36, 30, 36, 28)
        inner.setSpacing(12)

        # Pixelart
        art = QLabel()
        art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = QPixmap(str(splash_image()))
        if not pix.isNull():
            art.setPixmap(pix)
        inner.addWidget(art)

        # Titel + Version
        title = QLabel("Themisto")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inner.addWidget(title)

        version = QLabel(f"Version {__version__}")
        version.setObjectName("version")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inner.addWidget(version)

        desc = QLabel("Convert PDF, Word, Excel, Audio, Charts and many more to Markdown!")
        desc.setObjectName("desc")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setWordWrap(True)
        inner.addWidget(desc)

        loading = QLabel("Loading …")
        loading.setObjectName("loading")
        loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        inner.addWidget(loading)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)  # Platz für den Schatten
        outer.addWidget(card)

        self.adjustSize()
        self._center()

        QTimer.singleShot(duration_ms, self._finish)

    def _center(self) -> None:
        screen = self.screen() or (self.windowHandle() and self.windowHandle().screen())
        geo = screen.availableGeometry() if screen else None
        if geo is not None:
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def _finish(self) -> None:
        self.close()
        if self._on_finished is not None:
            self._on_finished()
