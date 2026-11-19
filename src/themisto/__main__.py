"""Einstiegspunkt: ``python -m themisto`` bzw. der ``themisto``-Befehl."""
from __future__ import annotations

import sys


def main() -> int:
    # Absoluter Import, damit der Einstieg sowohl als Modul
    # (``python -m themisto``) als auch als PyInstaller-Bundle funktioniert,
    # wo ``__main__`` kein Paketkontext hat.
    from themisto.gui import run

    return run()


if __name__ == "__main__":
    sys.exit(main())
