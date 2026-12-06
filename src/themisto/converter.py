"""Konvertierungs-Engine rund um MarkItDown.

Dieser Teil ist bewusst unabhängig von der grafischen Oberfläche gehalten,
damit er eigenständig getestet und wiederverwendet werden kann.
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Iterable, Optional

from markitdown import (
    MarkItDown,
    MarkItDownException,
    UnsupportedFormatException,
)

from .layout import AssetWriter, PdfOptions
from .pagination import PaginationSettings
from .pdf import ENGINE_LABELS, convert_document, safe_name

# Dateiendungen, die MarkItDown typischerweise verarbeiten kann. Wird nur zum
# Vorfiltern beim rekursiven Einsammeln von Ordnern genutzt; die eigentliche
# Format-Erkennung übernimmt MarkItDown selbst.
SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pdf",
        ".docx",
        ".doc",
        ".xlsx",
        ".xls",
        ".pptx",
        ".ppt",
        ".html",
        ".htm",
        ".csv",
        ".json",
        ".xml",
        ".txt",
        ".md",
        ".markdown",
        ".epub",
        ".msg",
        ".zip",
        ".rss",
        ".ipynb",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".bmp",
        ".tiff",
        ".webp",
        ".wav",
        ".mp3",
        ".m4a",
    }
)


class Status(str, Enum):
    """Ergebnisstatus einer einzelnen Konvertierung."""

    PENDING = "ausstehend"
    SUCCESS = "erfolgreich"
    SKIPPED = "übersprungen"
    FAILED = "fehlgeschlagen"


@dataclass
class ConversionItem:
    """Eine einzelne zu konvertierende Datei und ihr Ergebnis."""

    source: Path
    status: Status = Status.PENDING
    output_path: Optional[Path] = None
    message: str = ""


@dataclass
class BatchResult:
    """Zusammenfassung einer Stapelverarbeitung."""

    items: list[ConversionItem] = field(default_factory=list)

    @property
    def succeeded(self) -> int:
        return sum(1 for i in self.items if i.status is Status.SUCCESS)

    @property
    def failed(self) -> int:
        return sum(1 for i in self.items if i.status is Status.FAILED)

    @property
    def skipped(self) -> int:
        return sum(1 for i in self.items if i.status is Status.SKIPPED)

    @property
    def total(self) -> int:
        return len(self.items)


def collect_files(
    paths: Iterable[os.PathLike | str],
    *,
    recursive: bool = True,
    only_supported: bool = True,
) -> list[Path]:
    """Sammelt aus einer Mischung von Datei- und Ordnerpfaden die zu
    konvertierenden Dateien ein.

    Args:
        paths: beliebige Datei- und Ordnerpfade (z. B. aus Drag & Drop).
        recursive: bei Ordnern auch Unterordner durchsuchen.
        only_supported: nur Dateien mit bekannter Endung aufnehmen.

    Returns:
        Eine deduplizierte, sortierte Liste absoluter Dateipfade.
    """
    collected: set[Path] = set()

    for raw in paths:
        p = Path(raw).expanduser()
        if p.is_file():
            collected.add(p.resolve())
        elif p.is_dir():
            globber = p.rglob("*") if recursive else p.glob("*")
            for child in globber:
                if child.is_file():
                    collected.add(child.resolve())

    files = list(collected)
    if only_supported:
        files = [f for f in files if f.suffix.lower() in SUPPORTED_EXTENSIONS]
    files.sort()
    return files


def _resolve_output_path(
    source: Path,
    output_dir: Optional[Path],
    *,
    input_root: Optional[Path] = None,
    overwrite: bool = False,
) -> Path:
    """Bestimmt den Zielpfad einer Markdown-Datei.

    Ohne ``output_dir`` wird die Datei neben der Quelle abgelegt. Mit
    ``output_dir`` wird – sofern ``input_root`` gesetzt ist – die
    Unterordnerstruktur relativ zu ``input_root`` erhalten.
    """
    if output_dir is None:
        target = source.with_suffix(".md")
    else:
        if input_root is not None:
            try:
                relative = source.relative_to(input_root)
            except ValueError:
                relative = Path(source.name)
            target = (output_dir / relative).with_suffix(".md")
        else:
            target = output_dir / (source.stem + ".md")

    if not overwrite:
        target = _unique_path(target)
    return target


def _unique_path(path: Path) -> Path:
    """Hängt bei Bedarf ``_1``, ``_2`` … an, um ein Überschreiben zu vermeiden."""
    if not path.exists():
        return path
    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


class ThemistoConverter:
    """Dünner, GUI-unabhängiger Wrapper um MarkItDown für Stapelverarbeitung."""

    def __init__(self, *, enable_plugins: bool = False) -> None:
        self._md = MarkItDown(enable_plugins=enable_plugins)

    def convert_file(
        self,
        source: Path,
        output_dir: Optional[Path] = None,
        *,
        input_root: Optional[Path] = None,
        overwrite: bool = False,
        pagination: Optional[PaginationSettings] = None,
        pdf_layout: bool = True,
        pdf_options: Optional[PdfOptions] = None,
    ) -> ConversionItem:
        """Konvertiert eine einzelne Datei und schreibt die Markdown-Ausgabe.

        PDFs laufen durch die PDF-Pipeline (:mod:`themisto.pdf`), wenn
        ``pdf_layout`` gesetzt ist oder Seitenmarker aktiviert sind.
        Abbildungen und Seitenbilder landen in ``assets/<Name>/`` neben der
        Markdown-Datei. Mit aktiver ``pagination`` steht vor jeder Seite
        ``--- [S. X] ---``. Alle anderen Formate gehen unverändert durch
        MarkItDown.
        """
        item = ConversionItem(source=source)
        assets: Optional[AssetWriter] = None
        try:
            target = _resolve_output_path(
                source, output_dir, input_root=input_root, overwrite=overwrite
            )
            is_pdf = source.suffix.lower() == ".pdf"
            use_markers = is_pdf and pagination is not None and pagination.enabled
            opts = pdf_options or PdfOptions()
            markdown: Optional[str] = None
            info = ""

            folder = safe_name(target.stem)
            assets_dir = target.parent / "assets" / folder
            if is_pdf and overwrite and assets_dir.is_dir():
                # Bilder einer früheren Konvertierung dieser .md-Datei ersetzen.
                shutil.rmtree(assets_dir)

            if is_pdf and (use_markers or pdf_layout):
                if opts.figures or opts.formulas or opts.page_renders:
                    assets = AssetWriter(
                        assets_dir, f"assets/{folder}", obsidian=opts.obsidian
                    )
                try:
                    res = convert_document(
                        str(source),
                        pagination=pagination if use_markers else None,
                        options=opts,
                        assets=assets,
                        fallback_title=source.stem,
                    )
                    markdown = res.markdown
                    parts = [ENGINE_LABELS.get(res.engine, res.engine)]
                    if res.figures:
                        parts.append(f"{res.figures} Abbildungen")
                    if res.page_images:
                        parts.append(f"{res.page_images} Seitenbilder")
                    info = " (" + ", ".join(parts) + ")"
                except Exception:
                    if use_markers:
                        raise  # Seitenmarker kann MarkItDown nicht liefern
                    markdown = None  # Rückfall auf MarkItDown
                    if assets is not None:
                        assets.discard()
            if markdown is None:
                result = self._md.convert(str(source))
                markdown = result.markdown or ""
                if is_pdf and (use_markers or pdf_layout):
                    info = " (MarkItDown)"

            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(markdown, encoding="utf-8")

            item.status = Status.SUCCESS
            item.output_path = target
            item.message = f"→ {target.name}{info}"
        except UnsupportedFormatException as exc:
            item.status = Status.SKIPPED
            item.message = f"Nicht unterstütztes Format: {exc}"
        except (MarkItDownException, OSError, ValueError) as exc:
            item.status = Status.FAILED
            item.message = str(exc) or exc.__class__.__name__
        except Exception as exc:  # pragma: no cover - letzte Absicherung
            item.status = Status.FAILED
            item.message = f"Unerwarteter Fehler: {exc}"
        if item.status is not Status.SUCCESS and assets is not None:
            assets.discard()  # keine verwaisten Bilder ohne .md-Datei
        return item

    def convert_batch(
        self,
        files: list[Path],
        output_dir: Optional[Path] = None,
        *,
        input_root: Optional[Path] = None,
        overwrite: bool = False,
        pagination: Optional[PaginationSettings] = None,
        pdf_layout: bool = True,
        pdf_options: Optional[PdfOptions] = None,
        progress: Optional[Callable[[int, int, ConversionItem], None]] = None,
        should_cancel: Optional[Callable[[], bool]] = None,
    ) -> BatchResult:
        """Konvertiert mehrere Dateien.

        Args:
            files: einzusammelnde Dateien (z. B. aus :func:`collect_files`).
            output_dir: Zielordner oder ``None`` für Ablage neben der Quelle.
            input_root: Wurzel zur Erhaltung der Unterordnerstruktur.
            overwrite: vorhandene Zieldateien überschreiben.
            progress: Callback ``(erledigt, gesamt, item)`` nach jeder Datei.
            should_cancel: Callback, das ``True`` liefert, um abzubrechen.

        Returns:
            Eine :class:`BatchResult`-Zusammenfassung.
        """
        result = BatchResult()
        total = len(files)
        for index, source in enumerate(files, start=1):
            if should_cancel is not None and should_cancel():
                break
            item = self.convert_file(
                source,
                output_dir,
                input_root=input_root,
                overwrite=overwrite,
                pagination=pagination,
                pdf_layout=pdf_layout,
                pdf_options=pdf_options,
            )
            result.items.append(item)
            if progress is not None:
                progress(index, total, item)
        return result
