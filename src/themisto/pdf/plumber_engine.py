"""pdfplumber-Engine: die bisherige regelbasierte Erkennung (Rückfall).

Wird genutzt, wenn PyMuPDF nicht installiert ist oder an einem Dokument
scheitert. Die eigentliche Arbeit macht :mod:`themisto.layout`.
"""
from __future__ import annotations

from typing import Any

from ..pagination import convert_pdf
from .pymupdf_engine import EngineResult


def available() -> bool:
    try:
        import pdfplumber  # noqa: F401
    except Exception:
        return False
    return True


def convert(path: str, *, pagination: Any = None, options: Any = None, assets: Any = None) -> EngineResult:
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        metadata = dict(pdf.metadata or {})
        pages = len(pdf.pages)
    markdown = convert_pdf(path, pagination, options, assets)
    return EngineResult(
        markdown=markdown,
        metadata=metadata,
        first_page=markdown[:4000],
        pages=pages,
        figures=assets.count if assets is not None else 0,
    )
