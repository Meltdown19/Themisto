"""Hilfsfunktionen, um gebündelte Ressourcen zur Laufzeit zu finden.

Funktioniert sowohl im normalen Python-Lauf als auch im PyInstaller-Bundle
(dort liegt der entpackte Inhalt unter ``sys._MEIPASS``).
"""
from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative: str) -> Path:
    """Liefert den absoluten Pfad zu einer gebündelten Ressource.

    Args:
        relative: Pfad relativ zum ``themisto``-Paket, z. B. ``resources/splash.png``.
    """
    # PyInstaller entpackt Daten nach sys._MEIPASS/<zielordner>.
    base = getattr(sys, "_MEIPASS", None)
    if base is not None:
        candidate = Path(base) / "themisto" / relative
        if candidate.exists():
            return candidate
        # Fallback: direkt unter _MEIPASS
        candidate = Path(base) / relative
        if candidate.exists():
            return candidate

    # Normaler Lauf: relativ zu diesem Paket.
    return Path(__file__).resolve().parent / relative


def splash_image() -> Path:
    """Pfad zur Pixelart des Ladescreens."""
    return resource_path("resources/splash.png")


ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)


def icon_files() -> list[Path]:
    """Alle vorhandenen Icon-PNGs (eine Datei je Größe)."""
    files = [resource_path(f"resources/icons/icon-{s}.png") for s in ICON_SIZES]
    return [f for f in files if f.exists()]
