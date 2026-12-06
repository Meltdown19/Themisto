"""PDF-Pipeline von Themisto.

Einstieg: :func:`convert_document`.

Engines (in dieser Reihenfolge bei ``engine="auto"``):

1. ``pymupdf``  – pymupdf4llm mit ML-Layoutanalyse (Lesereihenfolge,
   mehrspaltig, Tabellen), Abbildungen und Seitenbilder via PyMuPDF.
2. ``pdfplumber`` – regelbasierte Erkennung aus :mod:`themisto.layout`.

Danach werden Silbentrennungen aufgelöst und, im Obsidian-Modus, ein
YAML-Frontmatter vorangestellt. Schlägt jede Engine fehl, wirft
:func:`convert_document` die letzte Ausnahme; der Aufrufer fällt dann auf
MarkItDown zurück.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from ..layout import PdfOptions
from . import plumber_engine, pymupdf_engine
from .postprocess import build_frontmatter, dehyphenate, safe_name

ENGINES = {"pymupdf": pymupdf_engine, "pdfplumber": plumber_engine}
ENGINE_LABELS = {"pymupdf": "PyMuPDF", "pdfplumber": "pdfplumber"}


@dataclass
class PdfResult:
    markdown: str
    engine: str
    pages: int
    figures: int
    page_images: int


def engine_order(choice: str) -> list[str]:
    """Reihenfolge der zu versuchenden Engines."""
    if choice in ENGINES:
        return [choice]
    return [name for name in ("pymupdf", "pdfplumber") if ENGINES[name].available()]


def convert_document(
    path: str,
    *,
    pagination: Any = None,
    options: Optional[PdfOptions] = None,
    assets: Any = None,
    fallback_title: Optional[str] = None,
) -> PdfResult:
    """Konvertiert ein PDF mit der ersten funktionierenden Engine."""
    opts = options or PdfOptions()
    last_exc: Optional[Exception] = None
    for name in engine_order(opts.engine):
        try:
            res = ENGINES[name].convert(path, pagination=pagination, options=opts, assets=assets)
        except Exception as exc:  # nächste Engine versuchen
            last_exc = exc
            if assets is not None:
                assets.discard()
            continue
        if not res.markdown.strip():
            last_exc = ValueError("kein Text gefunden (gescanntes PDF?)")
            if assets is not None:
                assets.discard()
            continue
        markdown = dehyphenate(res.markdown)
        if opts.obsidian:
            markdown = build_frontmatter(
                res.metadata,
                dehyphenate(res.first_page),
                fallback_title=fallback_title or Path(path).stem,
                title_hint=res.title_hint,
            ) + "\n" + markdown
        return PdfResult(
            markdown=markdown,
            engine=name,
            pages=res.pages,
            figures=res.figures,
            page_images=res.page_images,
        )
    raise last_exc or RuntimeError("keine PDF-Engine installiert")


__all__ = ["PdfOptions", "PdfResult", "convert_document", "engine_order", "safe_name", "ENGINE_LABELS"]
