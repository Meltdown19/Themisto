"""Einstiegspunkt für den PyInstaller-Build.

Separat von ``themisto/__main__.py``, damit PyInstaller das Paket ``themisto``
als echtes Paket bündelt und keine relativen Importe aus einem als Skript
geladenen ``__main__`` nötig sind.
"""
import sys

from themisto.gui import run

if __name__ == "__main__":
    sys.exit(run())
