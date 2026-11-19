# PyInstaller-Spec für Themisto.
# Baut eine eigenständige Executable (eine Datei) für die aktuelle Plattform.
#
#   pip install -e ".[build]"
#   python -m PyInstaller build.spec --clean --noconfirm
#
# Ergebnis: dist/Themisto (Linux) bzw. dist/Themisto.exe (Windows).

from PyInstaller.utils.hooks import collect_all, collect_submodules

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

# Das eigene Paket als echtes Paket einsammeln (nicht nur das Launcher-Skript).
hiddenimports += collect_submodules("themisto")

# Große, hier nicht benötigte Module ausschließen, um die Bundle-Größe zu senken.
excludes = [
    "tkinter",
    "test",
    "unittest",
    "pydoc",
    "pdb",
    "doctest",
    # Nicht genutzte Qt-Module (wir verwenden nur Core/Gui/Widgets):
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtBluetooth",
    "PySide6.QtPositioning",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtTest",
]

block_cipher = None

a = Analysis(
    ["launcher.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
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
    upx_exclude=[],
    console=False,  # GUI-Anwendung: kein Terminalfenster
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
