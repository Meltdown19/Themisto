"""Spaltenerkennung für PDF-Seiten.

pdfplumbers ``extract_text()`` sortiert Zeichen nur nach Höhe und dann nach
x-Position. Bei zweispaltigem Satz werden dadurch die Zeilen beider Spalten,
die auf gleicher Höhe liegen, zu einer Zeile verschmolzen.

Dieses Modul sucht stattdessen den leeren vertikalen Streifen zwischen zwei
Spalten (den Spaltenzwischenraum) und liest erst die linke, dann die rechte
Spalte. Zeilen über die volle Breite (Titel, Abstract, Bildunterschriften)
bleiben an ihrer Position und trennen die Spaltenblöcke voneinander.

Die Kernfunktionen arbeiten auf einfachen Wort-Dictionaries
(``text``, ``x0``, ``x1``, ``top``, ``bottom``), wie sie
``pdfplumber.Page.extract_words()`` liefert. Dadurch sind sie ohne PDF testbar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import median
from typing import Any, Optional

# Wörter werden um diesen Anteil ihrer Höhe seitlich "aufgeblasen", damit
# normale Wortabstände als belegt gelten und nur echte Spaltenzwischenräume
# frei bleiben.
_PAD_FACTOR = 0.4
# Gesuchter Bereich für den Spaltenzwischenraum (Anteil der Seitenbreite).
_GUTTER_SEARCH = (0.25, 0.75)
# Höchstens dieser Anteil der Zeilen darf den Zwischenraum überqueren
# (Titel, Kopf-/Fußzeilen). Mehr deutet auf einspaltigen Text hin.
_MAX_CROSSING_RATIO = 0.3
# Mindestanzahl Zeilen je Spalte, damit eine Seite als zweispaltig gilt.
_MIN_SIDE_LINES = 5
# Vertikaler Abstand (in Zeilenhöhen), ab dem ein neuer Absatz beginnt.
_PARAGRAPH_GAP = 0.7


@dataclass
class Line:
    """Eine Textzeile aus Wörtern mit ähnlicher vertikaler Position.

    Eine erkannte Tabelle wird ebenfalls als ``Line`` geführt (``table`` ist
    dann das fertige Markdown, ``x0``/``x1`` ihre horizontale Ausdehnung). So
    landet sie in der Lesereihenfolge an ihrer Position auf der Seite.
    """

    top: float
    bottom: float
    words: list[dict] = field(default_factory=list)
    table: Optional[str] = None
    x0: float = 0.0
    x1: float = 0.0

    def text(self) -> str:
        if self.table is not None:
            return self.table
        return " ".join(w["text"] for w in sorted(self.words, key=lambda w: w["x0"]))


def _cell(value: Optional[str]) -> str:
    """Zellinhalt für Markdown: Umbrüche zu Leerzeichen, ``|`` escapen."""
    return " ".join((value or "").split()).replace("|", "\\|")


def table_to_markdown(rows: list[list[Optional[str]]]) -> Optional[str]:
    """Wandelt Tabellenzeilen (wie von pdfplumber) in eine Markdown-Tabelle.

    Die erste Zeile wird zur Kopfzeile. Leere Zeilen und Spalten entfallen.

    Returns:
        Markdown oder ``None``, wenn weniger als 2 Zeilen oder 2 Spalten übrig
        bleiben (z. B. ein bloßer Rahmen um einen Absatz).
    """
    clean = [[_cell(c) for c in row] for row in rows if row and any(_cell(c) for c in row)]
    if len(clean) < 2:
        return None
    ncols = max(len(r) for r in clean)
    clean = [r + [""] * (ncols - len(r)) for r in clean]
    keep = [j for j in range(ncols) if any(r[j] for r in clean)]
    if len(keep) < 2:
        return None
    clean = [[r[j] for j in keep] for r in clean]

    header, *body = clean
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    out += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(out)


def _find_tables(page: Any) -> list[tuple[tuple[float, float, float, float], str]]:
    """Findet Tabellen mit Linien/Rahmen über pdfplumber.

    Returns:
        Liste aus (bbox, markdown). bbox = (x0, top, x1, bottom).
    """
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


def _inside(word: dict, bbox: tuple[float, float, float, float]) -> bool:
    cx = (word["x0"] + word["x1"]) / 2
    cy = (word["top"] + word["bottom"]) / 2
    x0, top, x1, bottom = bbox
    return x0 <= cx <= x1 and top <= cy <= bottom


def group_lines(words: list[dict], y_tolerance: float = 3.0) -> list[Line]:
    """Fasst Wörter mit nahezu gleicher Oberkante zu Zeilen zusammen."""
    lines: list[Line] = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if lines and abs(w["top"] - lines[-1].top) <= y_tolerance:
            ln = lines[-1]
            ln.words.append(w)
            ln.bottom = max(ln.bottom, w["bottom"])
        else:
            lines.append(Line(top=w["top"], bottom=w["bottom"], words=[w]))
    return lines


def _line_intervals(line: Line) -> list[list[float]]:
    """Horizontal belegte Bereiche einer Zeile (Wörter leicht verbreitert)."""
    if line.table is not None:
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

    # Belegung je x-Position (1-pt-Raster): wie viele Zeilen liegen dort?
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

    # Breitesten zusammenhängenden Bereich mit minimaler Belegung wählen.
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

    # Beide Seiten müssen genug Zeilen haben, sonst ist es keine Spalte.
    left = right = 0
    for ln, ivs in zip(lines, intervals):
        if _covers(ivs, gutter):
            continue
        if any(w["x1"] < gutter for w in ln.words):
            left += 1
        if any(w["x0"] > gutter for w in ln.words):
            right += 1
    if left < _MIN_SIDE_LINES or right < _MIN_SIDE_LINES:
        return None
    return gutter


def _render(lines: list[Line], line_height: float) -> str:
    """Zeilen zu Text verbinden; größere Abstände werden zu Absätzen."""
    parts: list[str] = []
    prev: Optional[Line] = None
    for ln in lines:
        if prev is not None:
            gap = ln.top - prev.bottom
            # Tabellen brauchen in Markdown eine Leerzeile davor und danach.
            is_break = (
                ln.table is not None
                or prev.table is not None
                or gap > _PARAGRAPH_GAP * line_height
            )
            parts.append("\n\n" if is_break else "\n")
        parts.append(ln.text())
        prev = ln
    return "".join(parts)


def order_columns(lines: list[Line], gutter: float) -> str:
    """Liest Spaltenblöcke links-dann-rechts, volle Zeilen an ihrer Position."""
    line_height = _line_height(lines)

    # Blöcke: ("full", [Zeilen]) oder ("cols", linke Zeilen, rechte Zeilen)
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
        if ln.table is not None:
            # Tabelle innerhalb einer Spalte: als Ganzes dieser Spalte zuordnen.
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
            out.append(_render(block[1], line_height))
        else:
            cols = [_render(c, line_height) for c in (block[1], block[2]) if c]
            # Einfacher Zeilenumbruch zwischen linker und rechter Spalte: Ein
            # Absatz, der am Spaltenende weiterläuft, bleibt in Markdown ein
            # zusammenhängender Absatz.
            out.append("\n".join(cols))
    return "\n\n".join(t for t in out if t.strip())


def _line_height(lines: list[Line]) -> float:
    heights = [ln.bottom - ln.top for ln in lines if ln.table is None]
    return (median(heights) if heights else 0.0) or 10.0


def extract_page_text(page: Any) -> str:
    """Layoutbewusste Textextraktion für eine pdfplumber-Seite.

    - Tabellen mit Linien/Rahmen werden als Markdown-Tabellen ausgegeben, an
      ihrer Position im Text.
    - Zweispaltige Seiten werden Spalte für Spalte gelesen.
    - Einspaltige Seiten ohne Tabelle verhalten sich wie ``extract_text()``.
    """
    tables = _find_tables(page)
    try:
        words = page.extract_words()
    except Exception:
        words = []
    if tables:
        words = [w for w in words if not any(_inside(w, bbox) for bbox, _ in tables)]

    lines = group_lines(words)
    lines += [
        Line(top=bbox[1], bottom=bbox[3], table=md, x0=bbox[0], x1=bbox[2])
        for bbox, md in tables
    ]
    lines.sort(key=lambda ln: ln.top)
    if not lines:
        return page.extract_text() or ""

    x0, _top, x1, _bottom = page.bbox
    gutter = find_gutter(lines, x0, x1)
    if gutter is not None:
        return order_columns(lines, gutter)
    if not tables:
        return page.extract_text() or ""
    return _render(lines, _line_height(lines))
