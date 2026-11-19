"""Einstiegspunkt: ``python -m themisto`` bzw. der ``themisto``-Befehl."""
from __future__ import annotations

import sys


def main() -> int:
    from .gui import run

    return run()


if __name__ == "__main__":
    sys.exit(main())
