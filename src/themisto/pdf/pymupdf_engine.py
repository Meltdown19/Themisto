"""PyMuPDF-Engine: Layoutanalyse mit pymupdf4llm, Seitenbilder mit PyMuPDF.

Ablauf je Dokument:
1. ``pymupdf4llm.to_markdown(page_chunks=True)`` liefert pro Seite Markdown in
   Lesereihenfolge (mehrspaltig, Überschriften, Listen, GFM-Tabellen). Ab
   pymupdf4llm 1.27 läuft dabei automatisch die ML-Layoutanalyse
   (PyMuPDF Layout, CPU).
2. Eingebettete Abbildungen schreibt pymupdf4llm in einen Temp-Ordner; sie
   werden in ``assets/<Dokument>/`` verschoben und neu verlinkt.
3. Jede Seite wird klassifiziert (Grafik, Formel, komplexe Tabelle). Solche
   Seiten bekommen zusätzlich ein Seitenbild mit ``page_dpi`` (Standard 200).
   Der Text bleibt immer erhalten; das Seitenbild ergänzt ihn.
4. pdfplumber dient als zweite Meinung für Tabellen mit Linien: Findet es auf
   einer Seite Tabellen, die pymupdf4llm übersehen hat, werden sie unter der
   Seite angehängt.

Die API von pymupdf4llm hat sich zwischen Versionen geändert. Unbekannte
Parameter werden deshalb automatisch weggelassen (:func:`_call_to_markdown`).
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import Any, Optional

from .. import layout as L
from ..pagination import page_label, page_marker
from .postprocess import strip_placeholders


@dataclass
class EngineResult:
    markdown: str
    metadata: dict = field(default_factory=dict)
    first_page: str = ""
    title_hint: Optional[str] = None
    pages: int = 0
    figures: int = 0
    page_images: int = 0


def available() -> bool:
    """Ist die Engine installiert?"""
    try:
        import pymupdf  # noqa: F401
        import pymupdf4llm  # noqa: F401
    except Exception:
        return False
    return True


# --- pymupdf4llm aufrufen -----------------------------------------------------
_UNEXPECTED = re.compile(r"unexpected keyword argument '(\w+)'")


def _call_to_markdown(module: Any, doc: Any, kwargs: dict) -> Any:
    """Ruft ``to_markdown`` auf und lässt Parameter weg, die die installierte
    Version nicht kennt."""
    kwargs = dict(kwargs)
    for _ in range(len(kwargs) + 1):
        try:
            return module.to_markdown(doc, **kwargs)
        except TypeError as exc:
            m = _UNEXPECTED.search(str(exc))
            if not m or m.group(1) not in kwargs:
                raise
            kwargs.pop(m.group(1))
    return module.to_markdown(doc)


def _chunks_for(result: Any, page_count: int) -> list[str]:
    """Seitentexte aus dem Ergebnis von ``to_markdown`` (Liste oder String)."""
    if isinstance(result, list) and len(result) == page_count:
        return [str((c or {}).get("text", "")) if isinstance(c, dict) else str(c) for c in result]
    if isinstance(result, list):
        text = "\n\n".join(str(c.get("text", "")) if isinstance(c, dict) else str(c) for c in result)
    else:
        text = str(result or "")
    # Seitenzuordnung unbekannt: alles als eine Seite behandeln.
    return [text] + [""] * (page_count - 1)


def _chunk_tables(result: Any, idx: int) -> list[tuple]:
    """Tabellen-BBoxen, die pymupdf4llm auf Seite ``idx`` erkannt hat."""
    try:
        tables = result[idx].get("tables") or []
    except Exception:
        return []
    boxes = []
    for t in tables:
        bbox = t.get("bbox") if isinstance(t, dict) else None
        if bbox and len(bbox) == 4:
            boxes.append(tuple(float(v) for v in bbox))
        else:
            boxes.append(None)
    return boxes


# --- Seitenanalyse --------------------------------------------------------------
def page_words(page: Any) -> list[dict]:
    """Wörter mit Schrift und Größe aus ``page.get_text("dict")``.

    Spans werden an Leerzeichen in Wörter zerlegt; die x-Positionen werden
    nach Zeichenanzahl aufgeteilt. Das Format entspricht dem der
    pdfplumber-Engine, damit dieselben Prüfungen (Formel, Fließtext) greifen.
    """
    words: list[dict] = []
    try:
        data = page.get_text("dict")
    except Exception:
        return words
    for block in data.get("blocks", []):
        if block.get("type", 0) != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = span.get("text", "")
                if not text.strip():
                    continue
                x0, y0, x1, y1 = span["bbox"]
                per_char = (x1 - x0) / max(len(text), 1)
                for m in re.finditer(r"\S+", text):
                    words.append(
                        dict(
                            text=m.group(0),
                            x0=x0 + m.start() * per_char,
                            x1=x0 + m.end() * per_char,
                            top=y0,
                            bottom=y1,
                            fontname=span.get("font", ""),
                            size=float(span.get("size", 0) or 0),
                        )
                    )
    return words


def title_hint(words: list[dict]) -> Optional[str]:
    """Text in der größten Schrift der ersten Seite (typisch der Titel)."""
    sized = [w for w in words if w.get("size")]
    if len(sized) < 5:
        return None
    biggest = max(w["size"] for w in sized)
    if biggest < 1.3 * median(w["size"] for w in sized):
        return None
    title_words = [w for w in sized if w["size"] >= biggest - 0.5]
    lines = L.group_lines(title_words)
    text = " ".join(ln.text() for ln in lines[:4])
    return text[:300] if len(text) >= 3 else None


def _rect(r: Any) -> tuple:
    return (float(r[0]), float(r[1]), float(r[2]), float(r[3]))


def _box_dict(b: tuple) -> dict:
    return dict(x0=b[0], top=b[1], x1=b[2], bottom=b[3])


def has_graphics(page: Any, words: list[dict], avoid: list[tuple]) -> bool:
    """Enthält die Seite Abbildungen oder Diagramme (nicht bloß Textkästen)?"""
    page_box = _rect(page.rect)
    page_area = L._area(page_box) or 1.0

    def ok(b: tuple, min_w: float, min_h: float) -> bool:
        if b[2] - b[0] < min_w or b[3] - b[1] < min_h:
            return False
        if L._area(b) > L._FIG_MAX_PAGE_SHARE * page_area and words:
            return False  # Seitenhintergrund
        if any(L._intersects(b, a) for a in avoid):
            return False  # Tabelle, kein Diagramm
        return not L.contains_prose(b, words)

    try:
        infos = page.get_image_info()
    except Exception:
        infos = []
    for info in infos:
        bbox = info.get("bbox")
        if bbox and ok(_rect(bbox), L._FIG_MIN_W, L._FIG_MIN_H):
            return True

    clusters: list[tuple] = []
    try:
        clusters = [_rect(r) for r in page.cluster_drawings()]
    except Exception:
        try:
            objs = [(_rect(d["rect"]), d.get("items") and any(i[0] == "c" for i in d["items"]))
                    for d in page.get_drawings()]
            clusters = [b for b, count, curves in L._cluster_drawings(objs)
                        if count >= 6 or (curves >= 2 and count >= 3)]
        except Exception:
            clusters = []
    for b in clusters:
        if ok(b, 60.0, 40.0) and L._text_share(b, words) <= L._FIG_MAX_TEXT_SHARE:
            return True
    return False


def has_formulas(words: list[dict]) -> bool:
    lines = L.group_lines([w for w in words])
    body = L.body_fonts(words)
    return any(L.is_formula_line(ln, body) for ln in lines)


def table_info(page: Any, borderless: bool) -> tuple[list[tuple], bool]:
    """Tabellen laut PyMuPDF: (BBoxen, mindestens eine ist komplex).

    Komplex = verbundene Zellen (leere Zellen durch Spannen), viele Spalten
    oder sehr viele Zeilen. Solche Tabellen verlieren in Markdown Struktur.
    """
    boxes: list[tuple] = []
    complex_ = False
    strategies = [{}] + ([{"strategy": "text"}] if borderless else [])
    for kw in strategies:
        try:
            found = page.find_tables(**kw).tables
        except Exception:
            continue
        for t in found:
            b = _rect(t.bbox)
            if any(L._intersects(b, o) for o in boxes):
                continue
            try:
                rows = t.extract()
            except Exception:
                rows = []
            if kw and not L.plausible_borderless_table(rows):
                continue
            boxes.append(b)
            cols = max((len(r) for r in rows), default=0)
            if any(c is None for r in rows for c in r) or cols >= 6 or len(rows) >= 15:
                complex_ = True
            elif kw:
                complex_ = True  # Tabelle ohne Linien: Struktur unsicher
    return boxes, complex_


# --- Bilder neu verlinken -----------------------------------------------------------
_IMG_LINK = re.compile(r"!\[([^\]]*)\]\(<?([^)>]+)>?\)")


def relink_images(text: str, tmp_dir: Path, assets: Any, page_no: int) -> tuple[str, int]:
    """Verschiebt von pymupdf4llm geschriebene Bilder in den Asset-Ordner und
    ersetzt die Links. Liefert (Text, Anzahl verschobener Bilder)."""
    moved = 0
    cache: dict[str, str] = {}

    def repl(m: re.Match) -> str:
        nonlocal moved
        target = m.group(2).strip()
        src = Path(target)
        if not src.is_absolute():
            src = tmp_dir / src.name
        if not src.is_file() or tmp_dir not in src.resolve().parents:
            # Bild nicht von uns geschrieben (z. B. externer Link): unverändert.
            return m.group(0) if not cache.get(target) else assets.embed(cache[target], "Abbildung")
        link = cache.get(target)
        if link is None:
            link = assets.add_file(src, assets.next_name(page_no, "fig"))
            cache[target] = link
            moved += 1
        return assets.embed(link, "Abbildung")

    return _IMG_LINK.sub(repl, text), moved


# --- Haupteinstieg ----------------------------------------------------------------
def convert(path: str, *, pagination: Any = None, options: Any = None, assets: Any = None) -> EngineResult:
    import pymupdf
    import pymupdf4llm

    opts = options or L.PdfOptions()
    markers = pagination is not None and getattr(pagination, "enabled", False)
    want_figures = assets is not None and opts.figures
    want_renders = assets is not None and opts.page_renders

    plumber = None
    try:
        import pdfplumber

        plumber = pdfplumber.open(path)
    except Exception:
        plumber = None

    tmp_dir = Path(tempfile.mkdtemp(prefix="themisto-"))
    doc = pymupdf.open(path)
    try:
        n = doc.page_count
        kwargs: dict = dict(
            page_chunks=True,
            show_progress=False,
            table_strategy="text" if opts.borderless_tables else "lines_strict",
        )
        if want_figures:
            kwargs.update(
                write_images=True,
                image_path=str(tmp_dir),
                image_format="png",
                dpi=opts.figure_dpi,
            )
        else:
            kwargs.update(write_images=False, embed_images=False)
        result = _call_to_markdown(pymupdf4llm, doc, kwargs)
        texts = _chunks_for(result, n)

        sections: list[str] = []
        figures = renders = 0
        first_words: list[dict] = []
        for idx in range(n):
            page = doc[idx]
            words = page_words(page)
            if idx == 0:
                first_words = words
            text = strip_placeholders(texts[idx] or "").strip()
            if want_figures:
                text, moved = relink_images(text, tmp_dir, assets, idx + 1)
                figures += moved
            else:
                text = _IMG_LINK.sub("", text).strip()

            extras: list[str] = []
            t_boxes, t_complex = table_info(page, opts.borderless_tables)
            known = [b for b in _chunk_tables(result, idx) if b] or t_boxes

            # pdfplumber als zweite Meinung: übersehene Tabellen anhängen.
            if plumber is not None and idx < len(plumber.pages):
                try:
                    found = L._find_tables(plumber.pages[idx])
                except Exception:
                    found = []
                missing = [md for b, md in found if not any(L._intersects(b, k) for k in known)]
                if len(found) > len(_chunk_tables(result, idx)) and missing:
                    t_complex = True
                    for md in missing:
                        extras.append("*Tabelle (mit pdfplumber rekonstruiert):*\n\n" + md)
                try:
                    plumber.pages[idx].close()
                except Exception:
                    pass

            reasons = []
            if want_renders:
                if has_graphics(page, words, t_boxes):
                    reasons.append("Grafik")
                if opts.formulas and has_formulas(words):
                    reasons.append("Formel")
                if t_complex:
                    reasons.append("komplexe Tabelle")
            if reasons:
                try:
                    pix = page.get_pixmap(dpi=opts.page_dpi)
                    link = assets.save_bytes(pix.tobytes("png"), f"page_{idx + 1:03d}.png")
                    label = page_label(idx, pagination) if markers else str(idx + 1)
                    extras.append(
                        f"*Seitenbild S. {label} ({', '.join(reasons)}):*\n\n"
                        + assets.embed(link, f"Seite {label}")
                    )
                    renders += 1
                except Exception:
                    pass  # Seitenbild ist eine Ergänzung; Text bleibt bestehen

            body = "\n\n".join(p for p in [text] + extras if p.strip())
            if markers:
                marker = page_marker(idx, pagination)
                sections.append(f"{marker}\n\n{body}" if body else marker)
            elif body:
                sections.append(body)

        return EngineResult(
            markdown="\n\n".join(sections).strip() + "\n",
            metadata=dict(doc.metadata or {}),
            first_page=texts[0] if texts else "",
            title_hint=title_hint(first_words),
            pages=n,
            figures=figures,
            page_images=renders,
        )
    finally:
        doc.close()
        if plumber is not None:
            try:
                plumber.close()
            except Exception:
                pass
        shutil.rmtree(tmp_dir, ignore_errors=True)
