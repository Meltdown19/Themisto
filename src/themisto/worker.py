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
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._files = files
        self._output_dir = output_dir
        self._input_root = input_root
        self._overwrite = overwrite
        self._enable_plugins = enable_plugins
        self._cancel = False

    def cancel(self) -> None:
        """Fordert den Abbruch nach der aktuell laufenden Datei an."""
        self._cancel = True

    def _should_cancel(self) -> bool:
        return self._cancel

    def _emit_progress(self, done: int, total: int, item: ConversionItem) -> None:
        self.progress.emit(done, total, item)

    def run(self) -> None:  # noqa: D401 - Qt-Einstiegspunkt
        converter = ThemistoConverter(enable_plugins=self._enable_plugins)
        result: BatchResult = converter.convert_batch(
            self._files,
            self._output_dir,
            input_root=self._input_root,
            overwrite=self._overwrite,
            progress=self._emit_progress,
            should_cancel=self._should_cancel,
        )
        self.finished_batch.emit(result)
