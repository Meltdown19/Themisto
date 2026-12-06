"""Hintergrund-Thread für die Stapelverarbeitung.

Hält die Oberfläche reaktionsfähig, indem die Konvertierung außerhalb des
Qt-Hauptthreads läuft. Fortschritt und Ergebnisse werden über Qt-Signale
zurückgemeldet.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QThread, Signal

from .converter import BatchResult, ConversionItem, ThemistoConverter


class ConversionWorker(QThread):
    """Führt eine Stapelkonvertierung in einem eigenen Thread aus."""

    progress = Signal(int, int, object)  # erledigt, gesamt, ConversionItem
    finished_batch = Signal(object)  # BatchResult

    def __init__(
        self,
        files: list[Path],
        output_dir: Optional[Path],
        *,
        input_root: Optional[Path] = None,
        overwrite: bool = False,
        enable_plugins: bool = False,
        pagination_map: Optional[dict] = None,
        pdf_layout: bool = True,
        pdf_options=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._files = files
        self._output_dir = output_dir
        self._input_root = input_root
        self._overwrite = overwrite
        self._enable_plugins = enable_plugins
        self._pagination_map = pagination_map or {}
        self._pdf_layout = pdf_layout
        self._pdf_options = pdf_options
        self._cancel = False

    def cancel(self) -> None:
        """Fordert den Abbruch nach der aktuell laufenden Datei an."""
        self._cancel = True

    def _should_cancel(self) -> bool:
        return self._cancel

    def _emit_progress(self, done: int, total: int, item: ConversionItem) -> None:
        self.progress.emit(done, total, item)

    def run(self) -> None:  # noqa: D401 - Qt-Einstiegspunkt
        # Eigene Schleife (statt convert_batch), damit jede Datei ihre eigenen
        # Seitenmarker-Einstellungen aus pagination_map erhalten kann.
        converter = ThemistoConverter(enable_plugins=self._enable_plugins)
        result = BatchResult()
        total = len(self._files)
        for index, source in enumerate(self._files, start=1):
            if self._should_cancel():
                break
            pagination = self._pagination_map.get(source)
            item = converter.convert_file(
                source,
                self._output_dir,
                input_root=self._input_root,
                overwrite=self._overwrite,
                pagination=pagination,
                pdf_layout=self._pdf_layout,
                pdf_options=self._pdf_options,
            )
            result.items.append(item)
            self._emit_progress(index, total, item)
        self.finished_batch.emit(result)
