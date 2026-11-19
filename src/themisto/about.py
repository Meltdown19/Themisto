"""About-Dialog mit Logo, Version, Repo-Link und Copyright."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from . import __copyright__, __license__, __repo_url__, __version__
from .resources import splash_image
from .style import ACCENT, Theme, DARK


class AboutDialog(QDialog):
    """Zeigt Programminfos: Pixelart, Version, Repo-Link, Copyright."""

    def __init__(self, parent: QWidget | None = None, theme: Theme | None = None) -> None:
        super().__init__(parent)
        t = theme or DARK
        self.setWindowTitle("Über Themisto")
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(10)

        # Pixelart (auf angenehme Breite skaliert)
        art = QLabel()
        art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = QPixmap(str(splash_image()))
        if not pix.isNull():
            art.setPixmap(
                pix.scaledToWidth(320, Qt.TransformationMode.SmoothTransformation)
            )
        layout.addWidget(art)

        title = QLabel("Themisto")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {t.text};")
        layout.addWidget(title)

        subtitle = QLabel("GUI für MarkItDown — Dateien & Ordner nach Markdown konvertieren")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(f"color: {t.text_dim};")
        layout.addWidget(subtitle)

        version = QLabel(f"Version {__version__}")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setStyleSheet(f"color: {ACCENT}; font-weight: 600;")
        layout.addWidget(version)

        # Repo-Link (anklickbar)
        link = QLabel(f'<a href="{__repo_url__}" style="color:{ACCENT};">{__repo_url__}</a>')
        link.setAlignment(Qt.AlignmentFlag.AlignCenter)
        link.setOpenExternalLinks(True)
        link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        layout.addWidget(link)

        copyright_label = QLabel(f"{__copyright__} · {__license__}-Lizenz")
        copyright_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        copyright_label.setStyleSheet(f"color: {t.text_dim}; font-size: 12px;")
        layout.addWidget(copyright_label)

        powered = QLabel(
            'Basiert auf <a href="https://github.com/microsoft/markitdown" '
            f'style="color:{ACCENT};">microsoft/markitdown</a>'
        )
        powered.setAlignment(Qt.AlignmentFlag.AlignCenter)
        powered.setOpenExternalLinks(True)
        powered.setStyleSheet(f"color: {t.text_dim}; font-size: 12px;")
        layout.addWidget(powered)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)
