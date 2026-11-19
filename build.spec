# PyInstaller-Spec für Themisto.
# Baut eine eigenständige Executable (eine Datei) für die aktuelle Plattform.
#
#   pip install -e ".[build]"
#   python -m PyInstaller build.spec --clean --noconfirm
#
# Ergebnis: dist/Themisto (Linux) bzw. dist/Themisto.exe (Windows).

import sys
from PyInstaller.utils.hooks import collect_all

# MarkItDown und einige seiner Abhängigkeiten laden Daten/Submodule dynamisch.
# collect_all stellt sicher, dass diese im Bundle landen.
datas, binaries, hiddenimports = [], [], []
for pkg in ("markitdown", "magika", "charset_normalizer"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

block_cipher = None

a = Analysis(
    ["src/themisto/__main__.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Themisto",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # GUI-Anwendung: kein Terminalfenster
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
