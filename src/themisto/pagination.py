"""Seitenmarker-Logik: Seitenzahlen berechnen und PDFs seitenweise umwandeln.

Konzept (vom Nutzer gesteuert, keine Heuristik):
- ``start``: die gedruckte Seitenzahl, die die *erste gezählte* Seite tragen soll.
- ``roman_prefix``: Anzahl Seiten am Anfang (Vorspann wie Deckblatt/Inhalt),
  die römisch nummeriert werden (I, II, III, …). Erst danach beginnt die
  arabische Zählung bei ``start``.

Beispiel: roman_prefix=2, start=30, 6 physische Seiten
    Seite 1 -> [S. I]
    Seite 2 -> [S. II]
    Seite 3 -> [S. 30]
    Seite 4 -> [S. 31]
    Seite 5 -> [S. 32]
    Seite 6 -> [S. 33]
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PaginationSettings:
    """Einstellungen für die Seitennummerierung eines Dokuments."""

    enabled: bool = False
    start: int = 1          # gedruckte Zahl der ersten gezählten Seite
    roman_prefix: int = 0   # Anzahl römisch nummerierter Vorspann-Seiten
    apply_to_all: bool = False  # im Batch für alle folgenden Dokumente übernehmen


def to_roman(n: int) -> str:
    """Wandelt eine positive Ganzzahl in eine (großgeschriebene) römische Zahl."""
    if n <= 0:
        return str(n)
    numerals = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    out = []
    for value, symbol in numerals:
        while n >= value:
            out.append(symbol)
            n -= value
    return "".join(out)


def page_label(physical_index: int, settings: PaginationSettings) -> str:
    """Liefert die anzuzeigende Seitenbezeichnung für eine physische Seite.

    Args:
        physical_index: 0-basierter Index der physischen Seite.
        settings: Nummerierungseinstellungen.

    Returns:
        Die Zahl als String – römisch für den Vorspann, sonst arabisch.
    """
    if physical_index < settings.roman_prefix:
        # Vorspann: I, II, III …
        return to_roman(physical_index + 1)
    # Arabische Zählung ab dem Start
    offset = physical_index - settings.roman_prefix
    return str(settings.start + offset)


def page_marker(physical_index: int, settings: PaginationSettings) -> str:
    """Erzeugt die komplette Markerzeile ``--- [S. X] ---`` für eine Seite."""
    return f"--- [S. {page_label(physical_index, settings)}] ---"


def count_pdf_pages(path: str) -> int:
    """Zählt die Seiten eines PDFs (via pdfplumber). 0 bei Fehler."""
    try:
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            return len(pdf.pages)
    except Exception:
        return 0


def convert_pdf_with_markers(path: str, settings: PaginationSettings) -> str:
    """Konvertiert ein PDF seitenweise und setzt vor jede Seite den Seitenmarker.

    Die Textextraktion erfolgt pro Seite mit pdfplumber und erkennt
    zweispaltigen Satz (siehe :mod:`themisto.layout`). Dieser Modus wird nur
    verwendet, wenn der Nutzer die Seitenmarker-Option aktiviert hat.

    Returns:
        Das zusammengesetzte Markdown mit Markerzeilen.

    Raises:
        Gibt Importfehler weiter, falls pdfplumber nicht verfügbar ist.
    """
    import pdfplumber

    from .layout import extract_page_text

    chunks: list[str] = []
    with pdfplumber.open(path) as pdf:
        for idx, page in enumerate(pdf.pages):
            marker = page_marker(idx, settings)
            text = extract_page_text(page)
            text = text.strip()
            if text:
                chunks.append(f"{marker}\n\n{text}")
            else:
                # Leere/graphische Seite: Marker trotzdem setzen, damit die
                # Seitenzählung stimmt.
                chunks.append(marker)
            page.close()
    return "\n\n".join(chunks).strip() + "\n"
