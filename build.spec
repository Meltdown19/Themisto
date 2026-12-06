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
# pdfplumber/pypdfium2 rendern die PDF-Seiten, aus denen Grafiken und Formeln
# ausgeschnitten werden; pypdfium2_raw enthält die native pdfium-Bibliothek.
for pkg in (
    "markitdown",
    "magika",
    "charset_normalizer",
    "pdfplumber",
    "pypdfium2",
    "pypdfium2_raw",
    # PyMuPDF-Engine: native MuPDF-Bibliothek, pymupdf4llm und die
    # ML-Layoutanalyse samt Modelldateien und ONNX-Laufzeit.
    "pymupdf",
    "pymupdf4llm",
    "pymupdf_layout",
    "onnxruntime",
):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

# Das eigene Paket als echtes Paket einsammeln (nicht nur das Launcher-Skript).
hiddenimports += collect_submodules("themisto")

# Nur eindeutig nicht benötigte Standardmodule ausschließen. Die vollständige
# Formatunterstützung von MarkItDown (PDF, Office, Audio, Bild, …) bleibt
# bewusst erhalten.
excludes = [
    "tkinter",
    "test",
    "unittest",
    "pydoc",
    "pdb",
    "doctest",
]

# Ressourcen (Splash-Pixelart, Icons) mit ins Bundle nehmen.
datas += [("src/themisto/resources", "themisto/resources")]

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
    # Icon der Windows-.exe (Explorer, Taskleiste). Linux-Binaries haben kein
    # eingebettetes Icon; dort setzt die App ihr Fenster-Icon selbst.
    icon="src/themisto/resources/icon.ico",
)
