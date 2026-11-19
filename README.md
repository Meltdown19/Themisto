# Themisto

Eine plattformübergreifende Desktop-Anwendung (Windows & Ubuntu/Linux), die Dateien
mit Hilfe von [MarkItDown](https://github.com/microsoft/markitdown) nach Markdown
konvertiert — mit grafischer Oberfläche, Drag & Drop und Stapelverarbeitung
(einzelne Dateien **und** ganze Ordner).

## Funktionen

- **Grafische Oberfläche** (PySide6 / Qt) — läuft nativ auf Windows und Linux.
- **Drag & Drop** von Dateien und Ordnern direkt in das Fenster.
- **Stapelverarbeitung**: beliebig viele Dateien und ganze Ordner auf einmal.
- **Rekursive Ordnererfassung** (optional) inkl. Unterordner.
- **Fortschrittsanzeige** mit Status pro Datei; die Oberfläche bleibt bedienbar,
  weil die Konvertierung in einem Hintergrund-Thread läuft.
- **Frei wählbarer Ausgabeordner** oder Ablage neben der Quelldatei.
- Erzeugt eine **eigenständige ausführbare Datei** pro Plattform (PyInstaller).

## Unterstützte Eingabeformate

Alle von MarkItDown unterstützten Formate, u. a. PDF, Word (`.docx`), Excel
(`.xlsx`/`.xls`), PowerPoint (`.pptx`), HTML, CSV, JSON, XML, EPUB, Outlook
(`.msg`), ZIP, Bilder und Audio sowie reine Textformate.

## Schnellstart (Entwicklung)

```bash
# 1. Virtuelle Umgebung anlegen
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows (PowerShell):
# .venv\Scripts\Activate.ps1

# 2. Abhängigkeiten installieren
pip install -e ".[dev]"

# 3. App starten
themisto
# oder:
python -m themisto
```

## Eigenständige Executable bauen

> PyInstaller erzeugt **keine** plattformübergreifende Datei. Die Windows-`.exe`
> muss auf Windows gebaut werden, die Linux-Binary auf Linux.

```bash
pip install -e ".[build]"
python -m PyInstaller build.spec --clean --noconfirm
```

Das Ergebnis liegt danach in `dist/` (`dist/Themisto` auf Linux,
`dist/Themisto.exe` auf Windows).

### Beide Plattformen automatisch bauen (GitHub Actions)

Dieses Repo enthält einen Workflow (`.github/workflows/build.yml`), der bei einem
Git-Tag `v*` automatisch die Windows- **und** die Linux-Binary baut und als
Release-Artefakte bereitstellt — ohne dass du selbst einen Windows-Rechner
brauchst.

```bash
git tag v0.1.0
git push origin v0.1.0
```

## Oberfläche

- Modernes, abgerundetes Dark-Theme (einheitlich auf Windows und Linux, kein
  nativer Windows-Look).
- **Ladescreen** mit Pixelart, Versionsnummer und Funktionsüberblick beim Start.

Die Pixelart des Ladescreens liegt als `src/themisto/resources/splash.png` bei
und lässt sich jederzeit neu erzeugen (reine Standardbibliothek, keine
Abhängigkeiten):

```bash
python scripts/gen_splash.py
```

## Lizenz

MIT — siehe [LICENSE](LICENSE).
