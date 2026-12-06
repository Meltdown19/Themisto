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

### Icon in Menü und Dock (Ubuntu/Linux)

Linux-Binaries enthalten kein eingebettetes Icon. Damit Themisto mit Icon im
Anwendungsmenü und im Dock erscheint, einmalig nach dem Build ausführen:

```bash
bash packaging/linux/install-desktop-entry.sh
```

Unter Windows ist das Icon direkt in der `.exe` enthalten.

### Beide Plattformen automatisch bauen (GitHub Actions)

Dieses Repo enthält einen Workflow (`.github/workflows/build.yml`), der bei einem
Git-Tag `v*` automatisch die Windows- **und** die Linux-Binary baut und als
Release-Artefakte bereitstellt — ohne dass du selbst einen Windows-Rechner
brauchst.

```bash
git tag v0.75
git push origin v0.75
```

## PDF-Layouterkennung

Die Option **„PDF-Layout erkennen (Tabellen & zwei Spalten)"** ist standardmäßig
aktiv. PDFs werden dann Seite für Seite gelesen:

- Tabellen mit Linien oder Rahmen werden als Markdown-Tabellen übernommen, an
  ihrer Stelle im Text. Die erste Zeile wird zur Kopfzeile.
- Zweispaltige Seiten werden erst links, dann rechts gelesen.

Dazu kommen drei Unteroptionen:

- **Grafiken als Bilder übernehmen** (Standard: an): Eingebettete Bilder und
  gezeichnete Diagramme werden als PNG gespeichert und an ihrer Stelle
  eingebunden. Die Bilder liegen im Ordner `<Name>_bilder` neben der
  Markdown-Datei:

  ```
  Bericht.md
  Bericht_bilder/s003-abbildung-1.png
  ```
  ```markdown
  ![Abbildung](<Bericht_bilder/s003-abbildung-1.png>)
  ```
- **Formeln als Bilder übernehmen** (Standard: an): Abgesetzte Formeln in
  Mathe-Schrift (LaTeX, Word-Formeleditor, MathType) werden als Bild
  ausgeschnitten statt als Zeichensalat ausgegeben. Der erkannte Rohtext steht
  im Alternativtext und bleibt so durchsuchbar. Formeln mitten im Satz bleiben
  Text.
- **Tabellen ohne Linien erkennen** (Standard: aus, experimentell): Findet
  auch Tabellen, die nur durch Abstände in Spalten stehen. Übernommen werden
  nur Tabellen ab 3×3 mit kurzen Zellen.

Die Erkennung arbeitet mit festen Regeln, ohne KI. Was sie nicht sicher
erkennt, bleibt als normaler Text erhalten. Ist „PDF-Layout erkennen“ aus,
gehen PDFs unverändert durch MarkItDown.

## Seitenmarker (nur PDF)

Optional kann vor jede PDF-Seite eine Zeile `--- [S. X] ---` eingefügt werden.
Aktiviere dazu in der Oberfläche **„Seitenmarker einfügen"**. Vor der
Konvertierung fragt das Programm pro PDF:

- **Erste gedruckte Seitenzahl** — die im Text gedruckte Nummer, bei der die
  Zählung beginnt (das Programm zählt ab dort einfach hoch, ohne Erkennung).
- **Römisch nummerierter Vorspann** — Anzahl der Anfangsseiten (Deckblatt,
  Inhaltsverzeichnis …), die römisch (I, II, III …) nummeriert werden. Erst
  danach beginnt die arabische Zählung bei der eingestellten Startzahl.

Beispiel (Vorspann = 2, Startzahl = 30):

```
--- [S. I] ---
--- [S. II] ---
--- [S. 30] ---
--- [S. 31] ---
```

Zweispaltige Seiten werden erkannt: Erst wird die linke, dann die rechte Spalte
gelesen. Zeilen über die volle Breite (Titel, Abstract, Bildunterschriften)
bleiben an ihrer Stelle. Einspaltige Seiten werden wie bisher verarbeitet.

Andere Formate (Word, Excel, PowerPoint, HTML …) besitzen keine festen Seiten;
dort wird die Option ignoriert und die Ausgabe bleibt in voller
MarkItDown-Qualität.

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

Das Programm-Icon (Pixelart „M↓“) wird genauso erzeugt:

```bash
python scripts/gen_icon.py
```

## Lizenz

MIT — siehe [LICENSE](LICENSE).
