"""Grafische Oberfläche von Themisto (PySide6 / Qt)."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .converter import ConversionItem, Status, collect_files
from .layout import PdfOptions
from .worker import ConversionWorker

# Status-Symbol je nach Ergebnis.
_STATUS_ICON = {
    Status.PENDING: "•",
    Status.SUCCESS: "✓",
    Status.SKIPPED: "–",
    Status.FAILED: "✗",
}


class DropListWidget(QListWidget):
    """Liste, die Dateien und Ordner per Drag & Drop entgegennimmt."""

    def __init__(self, on_drop, parent=None) -> None:
        super().__init__(parent)
        self._on_drop = on_drop
        self.setAcceptDrops(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setAlternatingRowColors(True)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.toLocalFile()]
            if paths:
                self._on_drop(paths)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)


class MainWindow(QMainWindow):
    """Hauptfenster der Anwendung."""

    def __init__(self, theme=None) -> None:
        super().__init__()
        self.setWindowTitle(f"Themisto {__version__} — MarkItDown GUI")
        self.resize(820, 740)

        # Zustand
        self._theme = theme  # aktuell angewendetes Theme (für Dialoge)
        self._paths: list[str] = []  # roh fallengelassene Datei-/Ordnerpfade
        self._worker: Optional[ConversionWorker] = None

        self._build_ui()

    # ----------------------------------------------------------------- UI --
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        root = QVBoxLayout(central)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        hint = QLabel(
            "Dateien oder Ordner hierher ziehen (Drag & Drop) "
            "oder über die Schaltflächen hinzufügen."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.list_widget = DropListWidget(self._add_paths)
        root.addWidget(self.list_widget, stretch=1)

        # Buttons zum Hinzufügen/Entfernen
        btn_row = QHBoxLayout()
        self.btn_add_files = QPushButton("Dateien hinzufügen…")
        self.btn_add_folder = QPushButton("Ordner hinzufügen…")
        self.btn_remove = QPushButton("Auswahl entfernen")
        self.btn_clear = QPushButton("Liste leeren")
        self.btn_about = QPushButton("Über…")
        self.btn_add_files.clicked.connect(self._choose_files)
        self.btn_add_folder.clicked.connect(self._choose_folder)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear.clicked.connect(self._clear_list)
        self.btn_about.clicked.connect(self._show_about)
        for b in (self.btn_add_files, self.btn_add_folder, self.btn_remove, self.btn_clear):
            btn_row.addWidget(b)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_about)
        root.addLayout(btn_row)

        # Optionen
        self.chk_recursive = QCheckBox("Unterordner einbeziehen (rekursiv)")
        self.chk_recursive.setChecked(True)
        self.chk_overwrite = QCheckBox("Vorhandene Dateien überschreiben")
        opt_row = QHBoxLayout()
        opt_row.addWidget(self.chk_recursive)
        opt_row.addWidget(self.chk_overwrite)
        opt_row.addStretch(1)
        root.addLayout(opt_row)

        # PDF-Pipeline
        from .pdf import ENGINE_LABELS, engine_order

        engines = engine_order("auto")
        engine_text = ENGINE_LABELS[engines[0]] if engines else "keine"
        self.chk_layout = QCheckBox("PDF-Layout erkennen (Lesereihenfolge, Spalten, Tabellen)")
        self.chk_layout.setChecked(True)
        layout_help = self._make_help_button(
            "Liest PDFs mit Layoutanalyse statt als reinen Text:\n\n"
            "• Mehrspaltige Seiten in der richtigen Lesereihenfolge\n"
            "• Tabellen als Markdown-Tabellen (GitHub-Format)\n"
            "• Überschriften, Listen, fett/kursiv\n"
            "• Am Zeilenende getrennte Wörter werden zusammengefügt\n\n"
            "Engine: PyMuPDF (pymupdf4llm), falls installiert, sonst die "
            "einfachere pdfplumber-Erkennung. Welche Engine eine Datei "
            "verarbeitet hat, steht in der Statuszeile.\n\n"
            "Ausgeschaltet: PDFs gehen unverändert durch MarkItDown."
        )
        layout_note = QLabel(f"(nur PDF · Engine: {engine_text})")
        layout_note.setObjectName("hint")
        layout_row = QHBoxLayout()
        layout_row.addWidget(self.chk_layout)
        layout_row.addWidget(layout_help)
        layout_row.addWidget(layout_note)
        layout_row.addStretch(1)
        root.addLayout(layout_row)

        # Unteroptionen der Layouterkennung (eingerückt)
        self.chk_figures = QCheckBox("Abbildungen exportieren")
        self.chk_figures.setChecked(True)
        figures_help = self._make_help_button(
            "In das PDF eingebettete Bilder und Diagramme werden als PNG "
            "gespeichert und an ihrer Stelle eingebunden.\n\n"
            "Beispiel für „Paper.pdf“:\n"
            "  Paper.md\n"
            "  assets/Paper/fig_p003_01.png\n\n"
            "Im Text (Obsidian-Format):  ![[assets/Paper/fig_p003_01.png]]"
        )
        figures_note = QLabel("→ assets/<Name>/fig_pXXX_NN.png")
        figures_note.setObjectName("hint")

        self.chk_renders = QCheckBox("Seitenbilder für Grafiken, Formeln & komplexe Tabellen")
        self.chk_renders.setChecked(True)
        renders_help = self._make_help_button(
            "Seiten mit Diagrammen, Formeln oder komplexen Tabellen (verbundene "
            "Zellen, sehr breit, ohne Linien) werden zusätzlich als ganzes Bild "
            "gespeichert (200 DPI). Der Text der Seite bleibt erhalten.\n\n"
            "Wozu: In Obsidian siehst du die Originalseite neben dem Text, und "
            "ein Vision-LLM kann daraus Formeln (LaTeX), Diagramme (Mermaid) "
            "oder Tabellen sauber abschreiben.\n\n"
            "Unter der Seite steht dann z. B.:\n"
            "  *Seitenbild S. 5 (Formel):*\n"
            "  ![[assets/Paper/page_005.png]]"
        )
        renders_note = QLabel("→ assets/<Name>/page_XXX.png, 200 DPI")
        renders_note.setObjectName("hint")

        self.chk_borderless = QCheckBox("Tabellen ohne Linien erkennen (experimentell)")
        borderless_help = self._make_help_button(
            "Sucht zusätzlich Tabellen, die nur durch Abstände ausgerichtet "
            "sind, ohne Linien oder Rahmen.\n\n"
            "Übernommen werden nur Tabellen ab 3 Zeilen und 3 Spalten mit "
            "kurzen Zellen. Solche Seiten bekommen außerdem ein Seitenbild, "
            "weil die Struktur unsicher ist.\n\n"
            "Experimentell: Gelegentlich wird Text, der zufällig in Spalten "
            "steht, als Tabelle ausgegeben. Bei Problemen ausschalten."
        )
        borderless_note = QLabel("→ standardmäßig aus")
        borderless_note.setObjectName("hint")

        self.chk_obsidian = QCheckBox("Obsidian-Format")
        self.chk_obsidian.setChecked(True)
        obsidian_help = self._make_help_button(
            "Für Obsidian optimierte Ausgabe:\n\n"
            "• YAML-Frontmatter am Dateianfang:\n"
            "  ---\n"
            "  title: \"Titel des Papers\"\n"
            "  authors:\n"
            "    - \"Anna Muster\"\n"
            "  year: 2024\n"
            "  tags:\n"
            "    - \"machine-learning\"\n"
            "  ---\n"
            "  (aus PDF-Metadaten und Seite 1; fehlende Werte bleiben leer)\n\n"
            "• Bilder als  ![[assets/Paper/page_005.png]]\n\n"
            "Ausgeschaltet: Standard-Markdown  ![Seite 5](<assets/Paper/page_005.png>)  "
            "und kein Frontmatter."
        )
        obsidian_note = QLabel("→ Frontmatter + ![[…]]-Einbettungen")
        obsidian_note.setObjectName("hint")

        for chk, help_btn, note in (
            (self.chk_figures, figures_help, figures_note),
            (self.chk_renders, renders_help, renders_note),
            (self.chk_borderless, borderless_help, borderless_note),
            (self.chk_obsidian, obsidian_help, obsidian_note),
        ):
            row = QHBoxLayout()
            row.setContentsMargins(26, 0, 0, 0)
            row.addWidget(chk)
            row.addWidget(help_btn)
            row.addWidget(note)
            row.addStretch(1)
            root.addLayout(row)

        # Seitenmarker-Option (nur PDF)
        self.chk_pages = QCheckBox("Seitenmarker einfügen  --- [S. X] ---")
        page_help = self._make_help_button(
            "Fügt vor jede Seite eine Zeile --- [S. X] --- ein.\n\n"
            "Nur für PDF-Dateien. Vor der Konvertierung fragt das Programm pro "
            "PDF, bei welcher gedruckten Seitenzahl gezählt werden soll, und "
            "zählt ab dort hoch.\n\n"
            "Andere Formate (Word, Excel, PPTX, HTML …) haben keine festen "
            "Seiten und bleiben unverändert."
        )
        page_note = QLabel("(nur PDF – andere Formate bleiben unverändert)")
        page_note.setObjectName("hint")
        page_row = QHBoxLayout()
        page_row.addWidget(self.chk_pages)
        page_row.addWidget(page_help)
        page_row.addWidget(page_note)
        page_row.addStretch(1)
        root.addLayout(page_row)

        # Unteroptionen nur aktiv, wenn die Layouterkennung läuft.
        self.chk_layout.toggled.connect(self._update_pdf_options)
        self.chk_pages.toggled.connect(self._update_pdf_options)
        self._update_pdf_options()

        # Ausgabeordner
        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Ausgabeordner:"))
        self.edit_output = QLineEdit()
        self.edit_output.setPlaceholderText("(leer = Markdown neben der Quelldatei ablegen)")
        self.btn_output = QPushButton("Wählen…")
        self.btn_output.clicked.connect(self._choose_output)
        out_row.addWidget(self.edit_output, stretch=1)
        out_row.addWidget(self.btn_output)
        root.addLayout(out_row)

        # Fortschritt
        self.progress = QProgressBar()
        self.progress.setValue(0)
        root.addWidget(self.progress)

        # Start/Abbrechen
        action_row = QHBoxLayout()
        self.btn_convert = QPushButton("Konvertieren")
        self.btn_convert.setObjectName("primary")
        self.btn_convert.clicked.connect(self._start_conversion)
        self.btn_cancel = QPushButton("Abbrechen")
        self.btn_cancel.setObjectName("danger")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_conversion)
        action_row.addStretch(1)
        action_row.addWidget(self.btn_cancel)
        action_row.addWidget(self.btn_convert)
        root.addLayout(action_row)

        self.status_label = QLabel("Bereit.")
        self.status_label.setObjectName("status")
        root.addWidget(self.status_label)

        self.setCentralWidget(central)

    # ------------------------------------------------------------ Aktionen --
    def _add_paths(self, paths: list[str]) -> None:
        added = 0
        for p in paths:
            if p and p not in self._paths:
                self._paths.append(p)
                QListWidgetItem(p, self.list_widget)
                added += 1
        if added:
            self._refresh_count()

    def _choose_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Dateien auswählen")
        if files:
            self._add_paths(files)

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Ordner auswählen")
        if folder:
            self._add_paths([folder])

    def _choose_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Ausgabeordner auswählen")
        if folder:
            self.edit_output.setText(folder)

    def _show_about(self) -> None:
        from .about import AboutDialog

        AboutDialog(self, theme=self._theme).exec()

    def _update_pdf_options(self, *_args) -> None:
        active = self.chk_layout.isChecked() or self.chk_pages.isChecked()
        for chk in (self.chk_figures, self.chk_renders, self.chk_borderless, self.chk_obsidian):
            chk.setEnabled(active)

    def _make_help_button(self, text: str):
        """Kleines rundes „?“-Symbol mit Hinweistext (Tooltip + Klick)."""
        from .page_dialog import _help_button
        from .style import DARK

        return _help_button(text, self._theme or DARK)

    def _remove_selected(self) -> None:
        for item in self.list_widget.selectedItems():
            text = item.text()
            if text in self._paths:
                self._paths.remove(text)
            self.list_widget.takeItem(self.list_widget.row(item))
        self._refresh_count()

    def _clear_list(self) -> None:
        self.list_widget.clear()
        self._paths.clear()
        self._refresh_count()

    def _refresh_count(self) -> None:
        self.status_label.setText(f"{len(self._paths)} Einträge in der Liste.")

    # --------------------------------------------------------- Konvertieren --
    def _start_conversion(self) -> None:
        if self._worker is not None:
            return
        if not self._paths:
            QMessageBox.information(self, "Themisto", "Bitte zuerst Dateien oder Ordner hinzufügen.")
            return

        recursive = self.chk_recursive.isChecked()
        files = collect_files(self._paths, recursive=recursive, only_supported=True)
        if not files:
            QMessageBox.warning(
                self,
                "Themisto",
                "Keine unterstützten Dateien gefunden.",
            )
            return

        output_text = self.edit_output.text().strip()
        output_dir = Path(output_text) if output_text else None

        # Gemeinsame Wurzel ermitteln, um die Ordnerstruktur im Ausgabeordner
        # zu erhalten (nur sinnvoll, wenn ein Ausgabeordner gesetzt ist).
        input_root: Optional[Path] = None
        if output_dir is not None:
            input_root = _common_root(files)

        # Seitenmarker: pro PDF Einstellungen abfragen (vor dem Start, im
        # GUI-Thread). Abbruch im Dialog bricht die ganze Aktion ab.
        pagination_map: dict[Path, object] = {}
        if self.chk_pages.isChecked():
            pagination_map = self._collect_pagination(files)
            if pagination_map is None:  # Nutzer hat abgebrochen
                self._set_running(False)
                self.status_label.setText("Abgebrochen.")
                return

        self.progress.setMaximum(len(files))
        self.progress.setValue(0)
        self._set_running(True)
        self.status_label.setText(f"Konvertiere {len(files)} Dateien…")

        self._worker = ConversionWorker(
            files,
            output_dir,
            input_root=input_root,
            overwrite=self.chk_overwrite.isChecked(),
            pagination_map=pagination_map,
            pdf_layout=self.chk_layout.isChecked(),
            pdf_options=PdfOptions(
                figures=self.chk_figures.isChecked(),
                formulas=self.chk_renders.isChecked(),
                page_renders=self.chk_renders.isChecked(),
                borderless_tables=self.chk_borderless.isChecked(),
                obsidian=self.chk_obsidian.isChecked(),
            ),
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_batch.connect(self._on_finished)
        self._worker.start()

    def _collect_pagination(self, files):
        """Fragt pro PDF die Seitennummerierung ab (vor dem Konvertieren).

        Returns:
            dict[Path, PaginationSettings] für die PDFs, oder ``None`` wenn der
            Nutzer im Dialog abbricht.
        """
        from .page_dialog import PageNumberDialog
        from .pagination import count_pdf_pages

        pdfs = [f for f in files if f.suffix.lower() == ".pdf"]
        if not pdfs:
            QMessageBox.information(
                self,
                "Themisto",
                "Seitenmarker sind nur für PDF-Dateien möglich. In der Auswahl "
                "ist kein PDF – es werden keine Marker eingefügt.",
            )
            return {}

        result: dict = {}
        shared = None  # „für alle übernehmen“-Einstellung
        is_batch = len(pdfs) > 1
        for pdf in pdfs:
            if shared is not None:
                # Startzahl ist dokumentspezifisch gedacht; „für alle“ nutzt
                # denselben Start/Vorspann bewusst für die ganze Reihe.
                from dataclasses import replace

                result[pdf] = replace(shared)
                continue

            page_count = count_pdf_pages(str(pdf)) or 0
            dialog = PageNumberDialog(
                pdf.name,
                page_count,
                is_batch=is_batch,
                theme=self._theme,
                parent=self,
            )
            if dialog.exec() != dialog.DialogCode.Accepted:
                return None
            settings = dialog.settings()
            result[pdf] = settings
            if settings.apply_to_all:
                shared = settings
        return result

    def _cancel_conversion(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.status_label.setText("Abbruch angefordert…")

    def _on_progress(self, done: int, total: int, item: ConversionItem) -> None:
        self.progress.setValue(done)
        icon = _STATUS_ICON.get(item.status, "•")
        self.status_label.setText(
            f"[{done}/{total}] {icon} {item.source.name} — {item.message}"
        )

    def _on_finished(self, result) -> None:
        self._set_running(False)
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        summary = (
            f"Fertig: {result.succeeded} erfolgreich, "
            f"{result.failed} fehlgeschlagen, "
            f"{result.skipped} übersprungen (von {result.total})."
        )
        self.status_label.setText(summary)
        QMessageBox.information(self, "Themisto", summary)

    def _set_running(self, running: bool) -> None:
        self.btn_convert.setEnabled(not running)
        self.btn_cancel.setEnabled(running)
        for b in (
            self.btn_add_files,
            self.btn_add_folder,
            self.btn_remove,
            self.btn_clear,
            self.btn_output,
        ):
            b.setEnabled(not running)


def _common_root(files: list[Path]) -> Optional[Path]:
    """Ermittelt den gemeinsamen übergeordneten Ordner einer Dateiliste."""
    if not files:
        return None
    try:
        import os

        common = os.path.commonpath([str(f) for f in files])
    except ValueError:
        return None
    root = Path(common)
    return root if root.is_dir() else root.parent


def _app_icon():
    """Programm-Icon mit einer Pixelart-Datei je Größe (kein Weichzeichnen)."""
    from PySide6.QtGui import QIcon

    from .resources import icon_files

    icon = QIcon()
    for f in icon_files():
        icon.addFile(str(f))
    return icon


def _set_windows_app_id() -> None:
    """Windows: eigene AppUserModelID setzen.

    Ohne sie gruppiert Windows das Fenster unter python.exe, und die Taskleiste
    zeigt beim Start über ``python -m themisto`` das Python-Icon.
    """
    import sys

    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Meltdown19.Themisto")
    except Exception:
        pass


def run() -> int:
    """Startet die Qt-Anwendung (Splash zuerst) und liefert den Exit-Code."""
    import sys

    from .splash import SplashScreen
    from .style import apply_theme

    _set_windows_app_id()

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Themisto")
    app.setApplicationVersion(__version__)
    # Linux (GNOME/KDE, v. a. Wayland): ordnet das Fenster der Desktop-Datei
    # themisto.desktop zu, damit Dock/Taskleiste das richtige Icon zeigen.
    app.setDesktopFileName("themisto")
    app.setWindowIcon(_app_icon())

    # System-Farbschema (hell/dunkel) erkennen und passendes Theme anwenden.
    theme = apply_theme(app)

    # Hauptfenster referenzhalten, erst nach dem Splash anzeigen.
    window = MainWindow(theme=theme)

    def show_main() -> None:
        window.show()
        window.raise_()
        window.activateWindow()

    splash = SplashScreen(on_finished=show_main, theme=theme)
    splash.show()

    return app.exec()
