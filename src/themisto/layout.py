"""Layouterkennung für PDF-Seiten.

Pro Seite werden erkannt und an ihrer Position in den Text eingesetzt:

- Tabellen mit Linien/Rahmen -> Markdown-Tabelle
- Tabellen ohne Linien (optional, experimentell) -> Markdown-Tabelle
- Grafiken (eingebettete Bilder und gezeichnete Diagramme) -> PNG-Datei
  plus Einbettung (siehe :meth:`AssetWriter.embed`)
- abgesetzte Formeln (eigene Zeile, Mathe-Schriften) -> PNG-Datei plus
  Einbettung mit dem Rohtext als durchsuchbarer Notiz

Dieses Modul ist die pdfplumber-Engine (Rückfall, wenn PyMuPDF fehlt).
Die Hilfsfunktionen für Schriften, Formeln und Fließtext nutzt auch die
PyMuPDF-Engine (:mod:`themisto.pdf.pymupdf_engine`).
- zweispaltiger Satz -> erst linke, dann rechte Spalte

Alles beruht auf Regeln, nicht auf KI. Wo eine Regel nicht greift, bleibt der
Inhalt als normaler Text erhalten. Schlägt das Speichern eines Bildes fehl,
bleibt ebenfalls der Text stehen, damit nichts verloren geht.

Die Kernfunktionen arbeiten auf einfachen Dictionaries (``text``, ``x0``,
``x1``, ``top``, ``bottom``, optional ``fontname``), wie sie pdfplumber
liefert. Dadurch sind sie ohne echtes PDF testbar.
"""
from __future__ import annotations

import math
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import Any, Callable, Optional

Box = tuple[float, float, float, float]  # (x0, top, x1, bottom)

# --- Spaltenerkennung ------------------------------------------------------
# Wörter werden um diesen Anteil ihrer Höhe seitlich "aufgeblasen", damit
# normale Wortabstände als belegt gelten und nur echte Spaltenzwischenräume
# frei bleiben.
_PAD_FACTOR = 0.4
# Gesuchter Bereich für den Spaltenzwischenraum (Anteil der Seitenbreite).
_GUTTER_SEARCH = (0.25, 0.75)
# Höchstens dieser Anteil der Zeilen darf den Zwischenraum überqueren.
_MAX_CROSSING_RATIO = 0.3
# Mindestanzahl Zeilen je Spalte, damit eine Seite als zweispaltig gilt.
_MIN_SIDE_LINES = 5
# Vertikaler Abstand (in Zeilenhöhen), ab dem ein neuer Absatz beginnt.
_PARAGRAPH_GAP = 0.7

# --- Grafiken --------------------------------------------------------------
_FIG_MIN_W, _FIG_MIN_H = 40.0, 30.0   # kleinere Objekte: Logos, Aufzählungszeichen
_FIG_CLUSTER_PAD = 8.0                # Abstand, bis zu dem Zeichenobjekte zusammengehören
_FIG_MAX_PAGE_SHARE = 0.85            # größer: Seitenrahmen/Hintergrund
_FIG_MAX_TEXT_SHARE = 0.3             # mehr Text: Textkasten/Codeblock, keine Grafik

# --- Formeln ---------------------------------------------------------------
# Teilstrings typischer Mathe-Schriften (LaTeX, Word, MathType, STIX …).
_MATH_FONT_HINTS = (
    "cmmi", "cmsy", "cmex", "cmbsy", "msam", "msbm", "eufm", "rsfs", "esint",
    "wasy", "math", "stix", "symbol", "mtsy", "mtmi", "mtex", "euclid",
)
# Operatoren, die in normalem Fließtext kaum vorkommen. Griechische Buchstaben
# fehlen bewusst, sonst würde griechischer Text als Formel gelten.
_MATH_SYMBOLS = set("∑∏∐∫∬∭∮√∛∞∂∇±∓×÷≤≥≠≈≅≡∝∈∉∋⊂⊃⊆⊇∪∩∧∨∀∃∄⇒⇐⇔↦⟨⟩‖")


@dataclass
class PdfOptions:
    """Optionen der PDF-Pipeline (beide Engines).

    - ``engine``: ``"auto"`` (PyMuPDF, falls installiert, sonst pdfplumber),
      ``"pymupdf"`` oder ``"pdfplumber"``.
    - ``figures``: eingebettete Abbildungen als PNG exportieren.
    - ``formulas``: Formeln behandeln. PyMuPDF-Engine: Seiten mit Formeln
      bekommen ein Seitenbild. pdfplumber-Engine: Formeln werden ausgeschnitten.
    - ``page_renders``: Seitenbilder (``page_dpi``) für Seiten mit Grafiken,
      Formeln oder komplexen Tabellen, für die Nachbearbeitung (Obsidian,
      Vision-LLM).
    - ``borderless_tables``: auch Tabellen ohne Linien suchen (experimentell).
    - ``obsidian``: YAML-Frontmatter und ``![[…]]``-Einbettungen.
    """

    engine: str = "auto"
    figures: bool = True
    formulas: bool = True
    page_renders: bool = True
    borderless_tables: bool = False
    obsidian: bool = True
    figure_dpi: int = 200
    formula_dpi: int = 220
    page_dpi: int = 200


class AssetWriter:
    """Speichert Bilder eines Dokuments in seinen Asset-Ordner.

    Der Ordner wird erst beim ersten Bild angelegt, damit PDFs ohne Grafiken
    keinen leeren Ordner hinterlassen. ``link_prefix`` ist der Pfad relativ
    zur Markdown-Datei, z. B. ``assets/Bericht``.

    Mit ``obsidian=True`` erzeugt :meth:`embed` Obsidian-Einbettungen
    (``![[assets/Bericht/page_003.png]]``), sonst Standard-Markdown.
    """

    def __init__(self, directory: Path, link_prefix: str, *, obsidian: bool = False) -> None:
        self.directory = directory
        self.link_prefix = link_prefix
        self.obsidian = obsidian
        self.count = 0
        self._created = False
        self._numbers: dict[str, int] = {}

    def _ensure_dir(self) -> None:
        if not self._created:
            self.directory.mkdir(parents=True, exist_ok=True)
            self._created = True

    def _link(self, name: str) -> str:
        self.count += 1
        return f"{self.link_prefix}/{name}"

    def next_name(self, page_no: int, kind: str) -> str:
        """Fortlaufender Dateiname je Seite und Art, z. B. ``fig_p003_01.png``."""
        key = f"{kind}_p{page_no:03d}"
        n = self._numbers.get(key, 0) + 1
        self._numbers[key] = n
        return f"{key}_{n:02d}.png"

    def save(self, image: Any, page_no: int, kind: str) -> str:
        """Speichert ein PIL-Bild und liefert den relativen Link dazu."""
        name = self.next_name(page_no, kind)
        self._ensure_dir()
        image.save(str(self.directory / name), format="PNG")
        return self._link(name)

    def save_bytes(self, data: bytes, name: str) -> str:
        """Schreibt fertige PNG-Daten (z. B. ein Seitenbild) unter ``name``."""
        self._ensure_dir()
        (self.directory / name).write_bytes(data)
        return self._link(name)

    def add_file(self, source: Path, name: str) -> str:
        """Verschiebt eine bereits erzeugte Bilddatei in den Asset-Ordner."""
        self._ensure_dir()
        shutil.move(str(source), str(self.directory / name))
        return self._link(name)

    def embed(self, link: str, alt: str = "", note: str = "") -> str:
        """Markdown zum Einbetten eines Bildes.

        ``note`` (z. B. der Rohtext einer Formel) bleibt durchsuchbar: in
        Obsidian als unsichtbarer Kommentar ``%% … %%``, sonst im Alt-Text.
        """
        if self.obsidian:
            md = f"![[{link}]]"
            return f"{md} %%{note}%%" if note else md
        label = f"{alt}: {note}" if alt and note else (alt or note)
        return f"![{label}](<{link}>)"

    def discard(self) -> None:
        """Entfernt alle in diesem Lauf gespeicherten Bilder wieder."""
        if self._created:
            shutil.rmtree(self.directory, ignore_errors=True)
            self._created = False
        self.count = 0


class PageRenderer:
    """Rendert eine PDF-Seite einmal je Auflösung und schneidet Bereiche aus."""

    def __init__(self, page: Any, writer: Optional[AssetWriter], page_no: int) -> None:
        self.page = page
        self.writer = writer
        self.page_no = page_no
        self._cache: dict[int, tuple] = {}

    def _rendered(self, dpi: int) -> tuple:
        if dpi not in self._cache:
            pimg = self.page.to_image(resolution=dpi)
            img = pimg.original
            base = tuple(getattr(pimg, "bbox", None) or self.page.bbox)
            scale = getattr(pimg, "scale", None) or img.width / (base[2] - base[0])
            self._cache[dpi] = (img, base, scale)
        return self._cache[dpi]

    def crop(self, bbox: Box, dpi: int, kind: str) -> Optional[str]:
        """Speichert den Bereich ``bbox`` als PNG. ``None`` bei Fehler."""
        if self.writer is None:
            return None
        try:
            img, base, scale = self._rendered(dpi)
            px0, ptop, px1, pbottom = self.page.bbox
            x0, top = max(bbox[0], px0), max(bbox[1], ptop)
            x1, bottom = min(bbox[2], px1), min(bbox[3], pbottom)
            box = (
                max(0, int((x0 - base[0]) * scale)),
                max(0, int((top - base[1]) * scale)),
                min(img.width, int(math.ceil((x1 - base[0]) * scale))),
                min(img.height, int(math.ceil((bottom - base[1]) * scale))),
            )
            if box[2] - box[0] < 2 or box[3] - box[1] < 2:
                return None
            return self.writer.save(img.crop(box), self.page_no, kind)
        except Exception:
            return None


@dataclass
class Line:
    """Eine Textzeile oder ein fertiger Block (Tabelle, Grafik, Formel).

    Bei einem Block enthält ``block`` das fertige Markdown, und ``x0``/``x1``
    geben seine horizontale Ausdehnung an. So landet er in der Lesereihenfolge
    an seiner Position auf der Seite.
    """

    top: float
    bottom: float
    words: list[dict] = field(default_factory=list)
    block: Optional[str] = None
    x0: float = 0.0
    x1: float = 0.0

    def text(self) -> str:
        if self.block is not None:
            return self.block
        return " ".join(w["text"] for w in sorted(self.words, key=lambda w: w["x0"]))


# --- Hilfsfunktionen für Rechtecke ------------------------------------------
def _box(obj: dict) -> Box:
    return (obj["x0"], obj["top"], obj["x1"], obj["bottom"])


def _area(b: Box) -> float:
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _intersects(a: Box, b: Box) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _union(a: Box, b: Box) -> Box:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _pad(b: Box, p: float) -> Box:
    return (b[0] - p, b[1] - p, b[2] + p, b[3] + p)


def _center_inside(obj: dict, b: Box) -> bool:
    cx = (obj["x0"] + obj["x1"]) / 2
    cy = (obj["top"] + obj["bottom"]) / 2
    return b[0] <= cx <= b[2] and b[1] <= cy <= b[3]


def _merge_boxes(boxes: list[Box]) -> list[Box]:
    """Fasst sich überlappende Rechtecke zusammen, bis keine mehr überlappen."""
    boxes = list(boxes)
    changed = True
    while changed:
        changed = False
        out: list[Box] = []
        for b in boxes:
            for i, o in enumerate(out):
                if _intersects(b, o):
                    out[i] = _union(b, o)
                    changed = True
                    break
            else:
                out.append(b)
        boxes = out
    return boxes


def _page_area(page: Any) -> float:
    return _area(tuple(page.bbox)) or 1.0


# --- Tabellen ----------------------------------------------------------------
def _cell(value: Optional[str]) -> str:
    """Zellinhalt für Markdown: Umbrüche zu Leerzeichen, ``|`` escapen."""
    return " ".join((value or "").split()).replace("|", "\\|")


def _clean_rows(rows: list[list[Optional[str]]]) -> list[list[str]]:
    """Leere Zeilen und Spalten entfernen, Zeilen auf gleiche Länge bringen."""
    clean = [[_cell(c) for c in row] for row in rows if row and any(_cell(c) for c in row)]
    if not clean:
        return []
    ncols = max(len(r) for r in clean)
    clean = [r + [""] * (ncols - len(r)) for r in clean]
    keep = [j for j in range(ncols) if any(r[j] for r in clean)]
    return [[r[j] for j in keep] for r in clean]


def table_to_markdown(rows: list[list[Optional[str]]]) -> Optional[str]:
    """Wandelt Tabellenzeilen (wie von pdfplumber) in eine Markdown-Tabelle.

    Die erste Zeile wird zur Kopfzeile. Liefert ``None`` bei weniger als
    2 Zeilen oder 2 Spalten (z. B. ein Rahmen um einen einzelnen Absatz).
    """
    clean = _clean_rows(rows)
    if len(clean) < 2 or len(clean[0]) < 2:
        return None
    header, *body = clean
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    out += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(out)


def _find_tables(page: Any) -> list[tuple[Box, str]]:
    """Tabellen mit Linien/Rahmen (pdfplumber-Standard)."""
    try:
        found = page.find_tables()
    except Exception:
        return []
    tables = []
    for t in found:
        try:
            md = table_to_markdown(t.extract())
        except Exception:
            continue
        if md:
            tables.append((tuple(t.bbox), md))
    return tables


def plausible_borderless_table(rows: list[list[Optional[str]]]) -> bool:
    """Prüft, ob eine Tabelle ohne Linien wirklich wie eine Tabelle aussieht.

    Die Text-Strategie von pdfplumber findet auch in normalem Fließtext
    "Spalten". Deshalb nur kurze Zellen, mindestens 3x3 und gut gefüllt.
    """
    clean = _clean_rows(rows)
    if len(clean) < 3 or len(clean[0]) < 3:
        return False
    cells = [c for r in clean for c in r]
    filled = [c for c in cells if c]
    if len(filled) / len(cells) < 0.5:
        return False
    long_cells = sum(1 for c in filled if len(c) > 40)
    return long_cells / len(filled) <= 0.2


def _find_borderless_tables(page: Any, avoid: list[Box]) -> list[tuple[Box, str]]:
    settings = {
        "vertical_strategy": "text",
        "horizontal_strategy": "text",
        "snap_tolerance": 3,
        "join_tolerance": 3,
        "intersection_tolerance": 5,
        "min_words_vertical": 3,
        "min_words_horizontal": 2,
    }
    try:
        found = page.find_tables(table_settings=settings)
    except Exception:
        return []
    page_area = _page_area(page)
    result = []
    for t in found:
        b = tuple(t.bbox)
        if _area(b) > 0.7 * page_area or any(_intersects(b, a) for a in avoid):
            continue
        try:
            rows = t.extract()
        except Exception:
            continue
        if not plausible_borderless_table(rows):
            continue
        md = table_to_markdown(rows)
        if md:
            result.append((b, md))
    return result


# --- Grafiken ----------------------------------------------------------------
def _cluster_drawings(objs: list[tuple[Box, bool]]) -> list[tuple[Box, int, int]]:
    """Gruppiert Linien/Rechtecke/Kurven, die nah beieinander liegen.

    Returns:
        Liste aus (bbox, Anzahl Objekte, davon Kurven).
    """
    clusters: list[list] = []  # [box_gepolstert, anzahl, kurven]
    for b, is_curve in sorted(objs, key=lambda o: o[0][1]):
        pb = _pad(b, _FIG_CLUSTER_PAD)
        hits = [c for c in clusters if _intersects(c[0], pb)]
        if not hits:
            clusters.append([pb, 1, int(is_curve)])
            continue
        first = hits[0]
        first[0] = _union(first[0], pb)
        first[1] += 1
        first[2] += int(is_curve)
        for other in hits[1:]:
            first[0] = _union(first[0], other[0])
            first[1] += other[1]
            first[2] += other[2]
            clusters.remove(other)
    # Clusters, die durch Wachstum nachträglich überlappen, zusammenführen.
    merged = True
    while merged:
        merged = False
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                if _intersects(clusters[i][0], clusters[j][0]):
                    a, b = clusters[i], clusters.pop(j)
                    a[0] = _union(a[0], b[0])
                    a[1] += b[1]
                    a[2] += b[2]
                    merged = True
                    break
            if merged:
                break
    return [(_pad(c[0], -_FIG_CLUSTER_PAD), c[1], c[2]) for c in clusters]


def _text_share(box: Box, words: list[dict]) -> float:
    area = _area(box) or 1.0
    return sum(_area(_box(w)) for w in words if _center_inside(w, box)) / area


def contains_prose(box: Box, words: list[dict]) -> bool:
    """Liegt in ``box`` normaler Fließtext?

    Diagramme enthalten nur kurze Beschriftungen. Fließtext erkennt man an
    Zeilen mit vielen, dicht gesetzten Wörtern. Solche Bereiche dürfen nie als
    Bild ausgeschnitten werden, sonst verschwindet der Text.
    """
    inside = [w for w in words if _center_inside(w, box)]
    if len(inside) > 60:
        return True
    prose = 0
    for ln in group_lines(inside):
        if len(ln.words) < 6:
            continue
        span = max(w["x1"] for w in ln.words) - min(w["x0"] for w in ln.words)
        filled = sum(w["x1"] - w["x0"] for w in ln.words)
        if span > 0 and filled / span >= 0.6:
            prose += 1
            if prose >= 2:
                return True
    return False


def find_figure_regions(page: Any, words: list[dict], avoid: list[Box]) -> list[Box]:
    """Bereiche mit eingebetteten Bildern oder gezeichneten Diagrammen.

    Bereiche, in denen Fließtext liegt, werden verworfen: Das sind
    Hintergrundbilder, Textkästen oder hinterlegte Absätze.
    """
    page_area = _page_area(page)
    boxes: list[Box] = []

    for im in getattr(page, "images", None) or []:
        b = _box(im)
        if b[2] - b[0] < _FIG_MIN_W or b[3] - b[1] < _FIG_MIN_H:
            continue
        # Großes Bild hinter Text = Seitenhintergrund, kein Inhalt.
        if words and _area(b) > 0.8 * page_area:
            continue
        if contains_prose(b, words):
            continue  # Bild liegt hinter Text (Kasten, Hintergrund)
        boxes.append(b)

    objs: list[tuple[Box, bool]] = []
    for kind in ("rects", "lines", "curves"):
        for o in getattr(page, kind, None) or []:
            if any(_center_inside(o, _pad(a, 2)) for a in avoid):
                continue  # z. B. Rahmenlinien einer erkannten Tabelle
            objs.append((_box(o), kind == "curves"))
    for b, count, curves in _cluster_drawings(objs):
        w, h = b[2] - b[0], b[3] - b[1]
        if w < _FIG_MIN_W or h < _FIG_MIN_H or _area(b) > _FIG_MAX_PAGE_SHARE * page_area:
            continue
        if not (count >= 6 or (curves >= 2 and count >= 3)):
            continue
        if _text_share(b, words) > _FIG_MAX_TEXT_SHARE:
            continue  # Textkasten, Codeblock, unterstrichene Links
        if contains_prose(b, words):
            continue
        boxes.append(b)

    merged = _merge_boxes([b for b in boxes if not any(_intersects(b, a) for a in avoid)])
    # Durch das Zusammenfassen kann ein Bereich doch Fließtext umschließen.
    return [b for b in merged if not contains_prose(b, words)]


# --- Formeln -------------------------------------------------------------------
def _is_math_font(fontname: Optional[str]) -> bool:
    name = (fontname or "").lower()
    return any(h in name for h in _MATH_FONT_HINTS)


def _is_neutral(c: str) -> bool:
    """Ziffern, Operatoren und Klammern: in Formeln oft in normaler Schrift
    gesetzt (LaTeX: CMR), deshalb weder für noch gegen eine Formel."""
    return c.isdigit() or c in "=+-−/*()[]{}.,;:!'|<>"


def _font_key(fontname: Optional[str]) -> str:
    """Schriftname ohne Subset-Präfix (``ABCDEF+``), kleingeschrieben."""
    name = (fontname or "").lower()
    return name.split("+", 1)[1] if "+" in name else name


def body_fonts(words: list[dict]) -> frozenset[str]:
    """Schriften des Fließtexts auf einer Seite.

    Das ist die häufigste Schrift sowie jede Schrift mit mehr als 35 % der
    Zeichen. Sie gelten nie als Mathe-Schrift, auch wenn ihr Name so aussieht
    (z. B. „STIXTwoText“, „Cambria Math“ als Textschrift).
    """
    counts: dict[str, int] = {}
    for w in words:
        key = _font_key(w.get("fontname"))
        counts[key] = counts.get(key, 0) + len(w["text"])
    total = sum(counts.values())
    if not total:
        return frozenset()
    top = max(counts, key=counts.get)
    return frozenset({top} | {k for k, v in counts.items() if v / total > 0.35})


_WORD_RE = re.compile(r"[^\W\d_]{5,}")


def is_formula_line(line: Line, body: frozenset[str] = frozenset()) -> bool:
    """Eine Zeile gilt als Formel, wenn ihre Buchstaben überwiegend in
    Mathe-Schrift gesetzt sind oder sie viele Mathe-Operatoren enthält.

    Beispiel LaTeX ``E = mc² (1)``: E und mc sind in CMMI (Mathe-Kursiv),
    ``=``, ``2`` und ``(1)`` in CMR und zählen nicht mit -> Formel.

    Nie als Formel gelten Zeilen mit drei oder mehr echten Wörtern (ab 5
    Buchstaben) und Zeichen in einer Schrift aus ``body`` (Fließtextschrift).
    """
    if line.block is not None or not line.words:
        return False
    if len(_WORD_RE.findall(" ".join(w["text"] for w in line.words))) >= 3:
        return False  # Satz, keine Formel
    counted = font = sym = total = 0
    for w in line.words:
        math_font = _is_math_font(w.get("fontname")) and _font_key(w.get("fontname")) not in body
        for c in w["text"]:
            if c.isspace():
                continue
            total += 1
            if c in _MATH_SYMBOLS:
                sym += 1
            if _is_neutral(c):
                continue
            counted += 1
            if math_font:
                font += 1
    if total == 0:
        return False
    if counted and font / counted >= 0.5:
        return True
    return sym / total >= 0.3


def _is_neutral_line(line: Line) -> bool:
    """Kurze Zeile nur aus Ziffern/Operatoren, z. B. ein Exponent oder „(3)“."""
    if line.block is not None or not line.words:
        return False
    chars = [c for w in line.words for c in w["text"] if not c.isspace()]
    return 0 < len(chars) <= 6 and all(_is_neutral(c) for c in chars)


def _alt_text(text: str, limit: int = 100) -> str:
    text = " ".join(re.sub(r"[\[\]()<>\\`*_|]", " ", text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def mark_formulas(
    lines: list[Line],
    renderer: PageRenderer,
    line_height: float,
    dpi: int,
    body: frozenset[str] = frozenset(),
) -> list[Line]:
    """Ersetzt Gruppen aufeinanderfolgender Formelzeilen durch ein Bild.

    Brüche, Hoch- und Tiefstellungen liegen auf mehreren "Zeilen"; diese
    werden zu einem Bereich zusammengefasst, solange der Abstand höchstens
    eine Zeilenhöhe beträgt.
    """
    out: list[Line] = []
    group: list[Line] = []

    def flush() -> None:
        if not group:
            return
        words = [w for ln in group for w in ln.words]
        box = (
            min(w["x0"] for w in words),
            min(w["top"] for w in words),
            max(w["x1"] for w in words),
            max(w["bottom"] for w in words),
        )
        link = renderer.crop(_pad(box, 3), dpi, "formula")
        if link:
            raw = _alt_text(" ".join(ln.text() for ln in group))
            md = renderer.writer.embed(link, "Formel", raw)
            out.append(Line(top=box[1], bottom=box[3], block=md, x0=box[0], x1=box[2]))
        else:
            out.extend(group)  # Speichern fehlgeschlagen: Text behalten
        group.clear()

    # Zeilen nur aus Ziffern/Operatoren (Exponent, Index, Gleichungsnummer)
    # gehören zur Formel, wenn sie direkt an eine Formelzeile grenzen.
    pending: list[Line] = []

    def near(a: list[Line], b: Line) -> bool:
        return bool(a) and b.top - max(x.bottom for x in a) <= line_height

    for ln in lines:
        if is_formula_line(ln, body):
            if group and not near(group + pending, ln):
                flush()
            if pending and (group or near(pending, ln)):
                group.extend(pending)
            else:
                out.extend(pending)
            pending.clear()
            group.append(ln)
        elif _is_neutral_line(ln):
            if group and not near(group + pending, ln):
                flush()
            pending.append(ln)
        else:
            if group and pending and near(group, pending[0]):
                group.extend(pending)
                pending.clear()
            flush()
            out.extend(pending)
            pending.clear()
            out.append(ln)
    if group and pending and near(group, pending[0]):
        group.extend(pending)
        pending.clear()
    flush()
    out.extend(pending)
    return out


# --- Zeilen und Spalten ----------------------------------------------------------
def _same_line(line: Line, word: dict) -> bool:
    """Wort gehört zur Zeile, wenn es sie vertikal ausreichend überlappt.

    Dadurch bleiben Hoch- und Tiefstellungen (Fußnotenzeichen, Einheiten) in
    ihrer Zeile, statt eine eigene Zeile zu bilden.
    """
    overlap = min(line.bottom, word["bottom"]) - max(line.top, word["top"])
    height = min(line.bottom - line.top, word["bottom"] - word["top"]) or 1.0
    # 30 %: Hochstellungen ragen bis zur Hälfte über die Zeile hinaus, zwei
    # normale Zeilen überlappen sich dagegen höchstens minimal.
    return overlap >= 0.3 * height


def group_lines(words: list[dict]) -> list[Line]:
    """Fasst Wörter zu Zeilen zusammen."""
    lines: list[Line] = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        target = next((ln for ln in reversed(lines[-3:]) if _same_line(ln, w)), None)
        if target is None:
            lines.append(Line(top=w["top"], bottom=w["bottom"], words=[w]))
        else:
            target.words.append(w)
            target.top = min(target.top, w["top"])
            target.bottom = max(target.bottom, w["bottom"])
    return lines


def _line_intervals(line: Line) -> list[list[float]]:
    """Horizontal belegte Bereiche einer Zeile (Wörter leicht verbreitert)."""
    if line.block is not None:
        return [[line.x0, line.x1]]
    ivs = sorted(
        (
            w["x0"] - (w["bottom"] - w["top"]) * _PAD_FACTOR,
            w["x1"] + (w["bottom"] - w["top"]) * _PAD_FACTOR,
        )
        for w in line.words
    )
    merged: list[list[float]] = []
    for a, b in ivs:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def _covers(intervals: list[list[float]], x: float) -> bool:
    return any(a <= x <= b for a, b in intervals)


def find_gutter(lines: list[Line], page_x0: float, page_x1: float) -> Optional[float]:
    """Sucht die x-Position eines Spaltenzwischenraums.

    Returns:
        Die x-Koordinate der Mitte des Zwischenraums oder ``None``, wenn die
        Seite nicht zweispaltig aussieht.
    """
    if len(lines) < 2 * _MIN_SIDE_LINES:
        return None
    width = page_x1 - page_x0
    if width <= 0:
        return None

    n = int(math.ceil(width)) + 2
    diff = [0] * (n + 1)
    intervals = [_line_intervals(ln) for ln in lines]
    for ivs in intervals:
        for a, b in ivs:
            ia = max(0, int(math.floor(a - page_x0)))
            ib = min(n - 1, int(math.ceil(b - page_x0)))
            if ia <= ib:
                diff[ia] += 1
                diff[ib + 1] -= 1
    coverage: list[int] = []
    running = 0
    for i in range(n):
        running += diff[i]
        coverage.append(running)

    lo = int(width * _GUTTER_SEARCH[0])
    hi = int(width * _GUTTER_SEARCH[1])
    window = coverage[lo : hi + 1]
    if not window:
        return None
    best = min(window)
    if best > _MAX_CROSSING_RATIO * len(lines):
        return None

    best_start, best_len, cur_start = 0, 0, None
    for i, c in enumerate(window + [None]):
        if c == best:
            if cur_start is None:
                cur_start = i
        elif cur_start is not None:
            if i - cur_start > best_len:
                best_start, best_len = cur_start, i - cur_start
            cur_start = None
    gutter = page_x0 + lo + best_start + best_len / 2

    left = right = 0
    for ln, ivs in zip(lines, intervals):
        if _covers(ivs, gutter):
            continue
        if ln.block is not None:
            if (ln.x0 + ln.x1) / 2 < gutter:
                left += 1
            else:
                right += 1
            continue
        if any(w["x1"] < gutter for w in ln.words):
            left += 1
        if any(w["x0"] > gutter for w in ln.words):
            right += 1
    if left < _MIN_SIDE_LINES or right < _MIN_SIDE_LINES:
        return None
    return gutter


def _line_height(lines: list[Line]) -> float:
    heights = [ln.bottom - ln.top for ln in lines if ln.block is None]
    return (median(heights) if heights else 0.0) or 10.0


def _render(lines: list[Line], line_height: float) -> str:
    """Zeilen zu Text verbinden; größere Abstände werden zu Absätzen."""
    parts: list[str] = []
    prev: Optional[Line] = None
    for ln in lines:
        if prev is not None:
            gap = ln.top - prev.bottom
            # Blöcke brauchen in Markdown eine Leerzeile davor und danach.
            is_break = (
                ln.block is not None
                or prev.block is not None
                or gap > _PARAGRAPH_GAP * line_height
            )
            parts.append("\n\n" if is_break else "\n")
        parts.append(ln.text())
        prev = ln
    return "".join(parts)


Post = Optional[Callable[[list[Line]], list[Line]]]


def order_columns(lines: list[Line], gutter: float, post: Post = None) -> str:
    """Liest Spaltenblöcke links-dann-rechts, volle Zeilen an ihrer Position.

    ``post`` wird auf jede Zeilenfolge in Lesereihenfolge angewendet (z. B.
    Formelerkennung), bevor sie zu Text wird.
    """
    line_height = _line_height(lines)
    apply = post or (lambda ls: ls)

    blocks: list[tuple] = []
    left: list[Line] = []
    right: list[Line] = []

    def flush() -> None:
        if left or right:
            blocks.append(("cols", left.copy(), right.copy()))
            left.clear()
            right.clear()

    for ln in lines:
        if _covers(_line_intervals(ln), gutter):
            flush()
            if blocks and blocks[-1][0] == "full":
                blocks[-1][1].append(ln)
            else:
                blocks.append(("full", [ln]))
            continue
        if ln.block is not None:
            (left if (ln.x0 + ln.x1) / 2 < gutter else right).append(ln)
            continue
        lw = [w for w in ln.words if (w["x0"] + w["x1"]) / 2 < gutter]
        rw = [w for w in ln.words if (w["x0"] + w["x1"]) / 2 >= gutter]
        if lw:
            left.append(Line(min(w["top"] for w in lw), max(w["bottom"] for w in lw), lw))
        if rw:
            right.append(Line(min(w["top"] for w in rw), max(w["bottom"] for w in rw), rw))
    flush()

    out: list[str] = []
    for block in blocks:
        if block[0] == "full":
            out.append(_render(apply(block[1]), line_height))
        else:
            cols = [_render(apply(c), line_height) for c in (block[1], block[2]) if c]
            # Einfacher Umbruch zwischen den Spalten: Ein Absatz, der am
            # Spaltenende weiterläuft, bleibt ein zusammenhängender Absatz.
            out.append("\n".join(cols))
    return "\n\n".join(t for t in out if t.strip())


# --- Einstieg --------------------------------------------------------------------
def _formulas_plausible(lines: list[Line], body: frozenset[str]) -> bool:
    """Sicherheitsnetz: Würde mehr als ein Viertel der Textzeilen einer Seite
    zur Formel, ist die Erkennung auf dieser Seite offensichtlich falsch. Dann
    bleibt die ganze Seite Text."""
    text_lines = [ln for ln in lines if ln.block is None]
    if not text_lines:
        return False
    hits = sum(1 for ln in text_lines if is_formula_line(ln, body))
    return hits <= 3 or hits / len(text_lines) <= 0.25


def _page_words(page: Any) -> list[dict]:
    try:
        return page.extract_words(extra_attrs=["fontname"])
    except TypeError:
        pass
    except Exception:
        return []
    try:
        return page.extract_words()
    except Exception:
        return []


def extract_page_text(
    page: Any,
    options: Optional[PdfOptions] = None,
    renderer: Optional[PageRenderer] = None,
) -> str:
    """Layoutbewusste Textextraktion für eine pdfplumber-Seite.

    Grafiken und Formeln werden nur ausgeschnitten, wenn ein ``renderer``
    übergeben wird (er speichert die Bilder). Einspaltige Seiten ohne erkannte
    Blöcke verhalten sich wie ``page.extract_text()``.
    """
    opts = options or PdfOptions()
    words = _page_words(page)
    body = body_fonts(words)

    blocks: list[tuple[Box, str]] = _find_tables(page)

    if renderer is not None and opts.figures:
        regions = [_pad(b, 2) for b in find_figure_regions(page, words, [b for b, _ in blocks])]
        covered = sum(1 for w in words if any(_center_inside(w, b) for b in regions))
        if words and covered > 40 and covered / len(words) > 0.3:
            regions = []  # Sicherheitsnetz: zu viel Text würde zum Bild
        for box in regions:
            link = renderer.crop(box, opts.figure_dpi, "fig")
            if link:
                blocks.append((box, renderer.writer.embed(link, "Abbildung")))

    if opts.borderless_tables:
        blocks += _find_borderless_tables(page, [b for b, _ in blocks])

    if blocks:
        words = [w for w in words if not any(_center_inside(w, b) for b, _ in blocks)]

    lines = group_lines(words)
    lines += [Line(top=b[1], bottom=b[3], block=md, x0=b[0], x1=b[2]) for b, md in blocks]
    lines.sort(key=lambda ln: ln.top)
    if not lines:
        return page.extract_text() or ""

    line_height = _line_height(lines)
    post: Post = None
    if renderer is not None and opts.formulas and _formulas_plausible(lines, body):
        post = lambda ls: mark_formulas(  # noqa: E731
            ls, renderer, line_height, opts.formula_dpi, body
        )

    x0, _top, x1, _bottom = page.bbox
    gutter = find_gutter(lines, x0, x1)
    if gutter is not None:
        return order_columns(lines, gutter, post)

    processed = post(lines) if post else lines
    if not any(ln.block is not None for ln in processed):
        return page.extract_text() or ""
    return _render(processed, line_height)
