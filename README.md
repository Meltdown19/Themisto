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

## PDF-Pipeline

Mit **„PDF-Layout erkennen"** (Standard: an) laufen PDFs durch eine eigene
Pipeline statt durch MarkItDown (`src/themisto/pdf/`):

| Engine | Wann | Was sie kann |
|---|---|---|
| **PyMuPDF** (`pymupdf4llm`) | wenn installiert (Standard) | ML-Layoutanalyse: Lesereihenfolge auch bei mehrspaltigen Papers, GFM-Tabellen, Überschriften, Listen |
| **pdfplumber** | Rückfall | regelbasiert: zwei Spalten, Tabellen mit Linien |
| MarkItDown | letzter Rückfall | reiner Text |

Welche Engine eine Datei verarbeitet hat, steht in der Statuszeile, z. B.
`→ Paper.md (PyMuPDF, 3 Abbildungen, 2 Seitenbilder)`.

Unteroptionen:

- **Abbildungen exportieren**: eingebettete Bilder als PNG.
- **Seitenbilder für Grafiken, Formeln & komplexe Tabellen**: Solche Seiten
  werden zusätzlich mit 200 DPI als Ganzes gespeichert. Der Text bleibt
  erhalten. Gedacht zum Nachsehen in Obsidian oder für ein Vision-LLM, das
  daraus LaTeX, Mermaid oder Tabellen erzeugt. „Komplex" heißt: verbundene
  Zellen, mindestens 6 Spalten oder 15 Zeilen, ohne Linien erkannt, oder von
  PyMuPDF übersehen und nur von pdfplumber gefunden.
- **Tabellen ohne Linien erkennen** (experimentell, Standard: aus).
- **Obsidian-Format**: YAML-Frontmatter und `![[…]]`-Einbettungen.

Ausgabe für `Paper.pdf`:

```
Paper.md
assets/Paper/fig_p003_01.png    Abbildung von Seite 3
assets/Paper/page_005.png       Seitenbild von Seite 5
```

```markdown
---
title: "Graph Networks for Molecules"
authors:
  - "Anna Muster"
year: 2023
tags:
  - "Graph-Neural-Networks"
---

… Text …

*Seitenbild S. 5 (Formel):*

![[assets/Paper/page_005.png]]
```

Frontmatter-Quellen: `title` aus den PDF-Metadaten, sonst der Text in der
größten Schrift auf Seite 1, sonst die erste Überschrift, sonst der
Dateiname. `authors` und `tags` (aus `keywords`) aus den Metadaten. `year`
aus „©"/„Published …" auf Seite 1, sonst aus dem Erstellungsdatum. Fehlt ein
Wert, bleibt das Feld leer.

Am Zeilenende getrennte Wörter werden zusammengefügt (`Informa-`/`tion` →
`Information`). Getrennt bleiben Ergänzungsstriche (`Ein- und Ausgang`),
großgeschriebene Fortsetzungen (`Nord-Süd`) und Wörter, die schon Bindestriche
enthalten (`state-of-the-art`).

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

Themisto selbst steht unter der MIT-Lizenz, siehe [LICENSE](LICENSE).

**Hinweis zu PyMuPDF:** Die PDF-Engine nutzt PyMuPDF und pymupdf4llm. Beide
stehen unter der **GNU AGPL v3** (alternativ kommerzielle Lizenz von Artifex).
Für die eigene Nutzung ist das unproblematisch. Wird die gebaute Executable an
andere weitergegeben, gelten für das Gesamtpaket die AGPL-Pflichten,
insbesondere die Bereitstellung des Quellcodes. Ohne PyMuPDF läuft Themisto
mit der pdfplumber-Engine weiter (`pip uninstall pymupdf4llm pymupdf
pymupdf-layout`).
