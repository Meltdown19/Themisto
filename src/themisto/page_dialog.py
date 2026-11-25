"""Dialog zur Festlegung der Seitennummerierung eines PDF-Dokuments.

Enthält Inline-Dokumentation: ein „?"-Symbol mit kurzer Erklärung je Feld
sowie dauerhaft sichtbare Beispiele direkt unter den Eingaben.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .pagination import PaginationSettings, page_marker
from .style import ACCENT, Theme, DARK


def _help_button(text: str, theme: Theme) -> QPushButton:
    """Kleines rundes „?"-Symbol, das bei Klick einen Hinweis als Tooltip zeigt."""
    btn = QPushButton("?")
    btn.setFixedSize(22, 22)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(
        f"""
        QPushButton {{
            border-radius: 11px;
            border: 1px solid {ACCENT};
            color: {ACCENT};
            background: transparent;
            font-weight: 700;
            padding: 0;
        }}
        QPushButton:hover {{ background: {ACCENT}; color: #10131a; }}
        """
    )
    btn.setToolTip(text)
    # Tooltip auch bei Klick anzeigen (nicht nur beim Hover).
    btn.clicked.connect(lambda: QToolTip.showText(btn.mapToGlobal(btn.rect().bottomLeft()), text, btn))
    return btn


class PageNumberDialog(QDialog):
    """Fragt für ein einzelnes PDF Startseite und Vorspann ab."""

    def __init__(
        self,
        filename: str,
        page_count: int,
        *,
        is_batch: bool = False,
        theme: Theme | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        t = theme or DARK
        self._settings = PaginationSettings(enabled=True)

        self.setWindowTitle("Seitennummerierung festlegen")
        self.setModal(True)
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)

        header = QLabel(f"<b>{filename}</b><br>{page_count} Seite(n) erkannt.")
        header.setTextFormat(Qt.TextFormat.RichText)
        header.setWordWrap(True)
        root.addWidget(header)

        intro = QLabel(
            "Vor jede Seite wird eine Zeile <code>--- [S. X] ---</code> eingefügt. "
            "Lege fest, welche <b>gedruckte</b> Seitenzahl die erste gezählte Seite "
            "trägt. Das Programm zählt ab dort einfach hoch – keine Erkennung nötig."
        )
        intro.setTextFormat(Qt.TextFormat.RichText)
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color: {t.text_dim};")
        root.addWidget(intro)

        form = QFormLayout()
        form.setSpacing(10)

        # --- Feld: Startseite -------------------------------------------
        self.spin_start = QSpinBox()
        self.spin_start.setRange(1, 999999)
        self.spin_start.setValue(1)
        self.spin_start.valueChanged.connect(self._update_examples)
        start_help = _help_button(
            "Die gedruckte Seitenzahl der ERSTEN gezählten Seite.\n\n"
            "Beispiel: Steht im PDF-Text auf der ersten Inhaltsseite „30“, "
            "dann trage hier 30 ein. Die Folgeseiten werden 31, 32, 33 …",
            t,
        )
        form.addRow(self._field_row("Erste gedruckte Seitenzahl:", self.spin_start, start_help))

        # --- Feld: Römischer Vorspann -----------------------------------
        self.spin_prefix = QSpinBox()
        self.spin_prefix.setRange(0, 999)
        self.spin_prefix.setValue(0)
        self.spin_prefix.valueChanged.connect(self._update_examples)
        prefix_help = _help_button(
            "Anzahl der Seiten am Anfang (Deckblatt, Inhaltsverzeichnis …), "
            "die römisch nummeriert werden sollen: I, II, III …\n\n"
            "Erst DANACH beginnt die arabische Zählung bei der oben "
            "eingestellten Startzahl.\n\n"
            "0 = kein römischer Vorspann.",
            t,
        )
        form.addRow(self._field_row("Römisch nummerierter Vorspann:", self.spin_prefix, prefix_help))

        root.addLayout(form)

        # --- Beispiel-Vorschau (immer sichtbar) -------------------------
        ex_title = QLabel("Beispiel (Vorschau):")
        ex_title.setStyleSheet(f"color: {t.text_dim}; font-size: 12px;")
        root.addWidget(ex_title)

        self.examples = QLabel()
        self.examples.setStyleSheet(
            f"background: {t.surface_2}; border: 1px solid {t.border}; "
            f"border-radius: 8px; padding: 10px; font-family: monospace; color: {t.text};"
        )
        self.examples.setTextFormat(Qt.TextFormat.PlainText)
        root.addWidget(self.examples)

        # --- Batch-Option ------------------------------------------------
        if is_batch:
            self.chk_all = QCheckBox("Diese Einstellung für alle weiteren PDFs übernehmen")
            root.addWidget(self.chk_all)
        else:
            self.chk_all = None

        # --- Buttons -----------------------------------------------------
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._update_examples()

    def _field_row(self, label_text: str, field: QWidget, help_btn: QPushButton) -> QWidget:
        """Baut eine Zeile: Eingabefeld + „?“-Hilfe nebeneinander."""
        row = QWidget()
        hbox = QHBoxLayout(row)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.setSpacing(8)
        hbox.addWidget(field, stretch=1)
        hbox.addWidget(help_btn)
        # Label gibt QFormLayout separat vor; hier nur das Feld+Hilfe.
        field.setMinimumWidth(120)
        return row

    def _update_examples(self) -> None:
        """Aktualisiert die sichtbare Beispielvorschau live."""
        s = PaginationSettings(
            enabled=True,
            start=self.spin_start.value(),
            roman_prefix=self.spin_prefix.value(),
        )
        # Zeige die ersten paar Seiten als Vorschau.
        lines = []
        preview_pages = min(6, max(4, s.roman_prefix + 3))
        for i in range(preview_pages):
            lines.append(f"Seite {i + 1}:   {page_marker(i, s)}")
        if s.roman_prefix > 0:
            note = (
                f"(Seiten 1–{s.roman_prefix} römisch, "
                f"ab Seite {s.roman_prefix + 1} arabisch ab {s.start})"
            )
        else:
            note = f"(durchgehend arabisch ab {s.start})"
        self.examples.setText("\n".join(lines) + "\n\n" + note)

    def settings(self) -> PaginationSettings:
        """Liefert die vom Nutzer gewählten Einstellungen."""
        self._settings.start = self.spin_start.value()
        self._settings.roman_prefix = self.spin_prefix.value()
        self._settings.apply_to_all = bool(self.chk_all and self.chk_all.isChecked())
        return self._settings
