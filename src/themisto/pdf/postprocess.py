"""Nachbearbeitung des PDF-Markdowns für Obsidian.

- :func:`dehyphenate`: am Zeilenende getrennte Wörter wieder zusammenfügen
- :func:`strip_placeholders`: Platzhalter der Engine für ausgelassene Bilder entfernen
- :func:`build_frontmatter`: YAML-Frontmatter (title, authors, year, tags)
- :func:`safe_name`: Dateinamen, die in Obsidian-Links funktionieren

Alles hier ist reines Python ohne PDF-Bibliothek und daher direkt testbar.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
from typing import Iterable, Optional

# Nach diesen Wörtern ist ein Bindestrich am Zeilenende ein echter
# Ergänzungsstrich („Ein- und Ausgang“) und keine Silbentrennung.
_CONJUNCTIONS = frozenset(
    {"und", "oder", "bzw", "sowie", "bis", "noch", "als", "wie",
     "and", "or", "nor", "to", "vs", "versus"}
)
# Zeilen, die Markdown-Struktur einleiten: nie mit der Vorzeile verbinden.
_BLOCK_STARTS = ("|", "#", "- ", "* ", "+ ", ">", "!", "```", "---")

# Erstes Token der Folgezeile: Wortrest, angehängte Satzzeichen, Rest der Zeile.
_WORD_START = re.compile(r"^(\s*)([^\W\d_]+)([^\s\w]*)(.*)$")
_HYPHEN_END = re.compile(r"([^\W\d_])[-\u00ad]$")


def dehyphenate(markdown: str) -> str:
    """Fügt am Zeilenende getrennte Wörter zusammen.

    ``Informa-`` + ``tion ist`` -> ``Information`` + ``ist``. Der Rest der
    Folgezeile bleibt in seiner Zeile, damit sich Zeilenlängen und Absätze
    nicht verschieben.

    Getrennt bleibt, wenn
    - vor dem Strich ein Großbuchstabe oder eine Ziffer steht (``ABC-``, ``E-``),
    - die Folgezeile groß anfängt (``Nord-`` / ``Süd``: echter Bindestrich),
    - die Folgezeile mit einer Konjunktion anfängt (``Ein-`` / ``und Ausgang``),
    - eine der Zeilen eine Tabelle, Überschrift, Liste oder ein Codeblock ist.

    Weiche Trennstriche (U+00AD) werden immer entfernt.
    """
    lines = markdown.split("\n")
    out: list[str] = []
    in_code = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("```"):
            in_code = not in_code
            out.append(line)
            i += 1
            continue
        if in_code:
            out.append(line)
            i += 1
            continue
        while i + 1 < len(lines):
            m = _HYPHEN_END.search(line)
            nxt = lines[i + 1]
            if (
                not m
                or not m.group(1).islower()
                or line.lstrip().startswith(_BLOCK_STARTS)
                or not nxt.strip()
                or nxt.lstrip().startswith(_BLOCK_STARTS)
            ):
                break
            w = _WORD_START.match(nxt)
            if not w or not w.group(2)[0].islower() or w.group(2).lower() in _CONJUNCTIONS:
                break
            # Enthält das Wort schon Bindestriche („state-of-the-“), ist der
            # Strich am Zeilenende ein echter Bindestrich und bleibt stehen.
            last_token = line.rsplit(None, 1)[-1][:-1]
            keep = "-" if "-" in last_token and line[-1] == "-" else ""
            line = line[:-1] + keep + w.group(2) + w.group(3)
            rest = w.group(4).lstrip()
            if rest:
                lines[i + 1] = rest
                break
            # Folgezeile bestand nur aus dem Wortrest: entfernen, weiterprüfen.
            del lines[i + 1]
        out.append(line.replace("\u00ad", ""))
        i += 1
    return "\n".join(out)


# Platzhalter, die pymupdf4llm für ausgelassene Bilder und Bildtexte einsetzt.
_PLACEHOLDERS = (
    re.compile(r"\*\*==>[^\n]*?<==\*\*"),
    re.compile(r"^\*\*-{3,}\s*(Start|End) of picture text\s*-{3,}\*\*(<br>)?\s*$", re.MULTILINE),
)


def strip_placeholders(markdown: str) -> str:
    for rx in _PLACEHOLDERS:
        markdown = rx.sub("", markdown)
    return re.sub(r"\n{3,}", "\n\n", markdown)


def safe_name(stem: str) -> str:
    """Ordner-/Dateiname ohne Zeichen, die Obsidian-Links brechen (``[]#^|``)."""
    name = re.sub(r'[\[\]#^|\\/:*?"<>]', "_", stem).strip(" .")
    return name or "dokument"


# --- Frontmatter -------------------------------------------------------------
_BAD_TITLE = re.compile(
    r"^(untitled|unbenannt|title|titel|document|dokument|microsoft word\s*-.*|.*\.(docx?|pdf|tex|dvi|indd|odt|rtf))$",
    re.IGNORECASE,
)
_HEADING = re.compile(r"^#{1,3}\s+(.+?)\s*#*\s*$", re.MULTILINE)
_YEAR = r"((?:19|20)\d{2})"
_YEAR_HINTS = (
    re.compile(r"(?:©|\(c\)|copyright)\s*" + _YEAR, re.IGNORECASE),
    re.compile(
        r"(?:published|publiziert|veröffentlicht|accepted|angenommen|received|eingereicht)"
        r"[^\n]{0,40}?" + _YEAR,
        re.IGNORECASE,
    ),
)


def _clean_inline(text: str) -> str:
    text = re.sub(r"[*_`]+", "", text)
    text = re.sub(r"<br\s*/?>", " ", text)
    return " ".join(text.split())


def _valid_title(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    text = _clean_inline(text)
    if len(text) < 3 or len(text) > 300 or _BAD_TITLE.match(text) or "\\" in text:
        return None
    return text


def guess_title(meta: dict, first_page: str, hint: Optional[str], fallback: str) -> str:
    """Titel: PDF-Metadaten, sonst größte Schrift auf Seite 1, sonst erste
    Überschrift, sonst Dateiname."""
    for candidate in (meta.get("title"), hint):
        t = _valid_title(candidate)
        if t:
            return t
    for m in _HEADING.finditer(first_page or ""):
        t = _valid_title(m.group(1))
        if t:
            return t
    return fallback


def split_authors(raw: Optional[str]) -> list[str]:
    """``"A. Muster; B. Beispiel"`` / ``"A and B"`` / ``"A, B"`` -> Liste.

    ``"Muster, Anna"`` (Nachname, Vorname) bleibt ein einziger Name.
    """
    if not raw or not raw.strip():
        return []
    text = raw.strip()
    if ";" in text:
        parts = text.split(";")
    else:
        parts = re.split(r"\s+(?:and|und|&)\s+", text)
        if len(parts) == 1 and "," in text:
            pieces = [p.strip() for p in text.split(",")]
            # Nur bei vollständigen Namen trennen, nicht bei "Nachname, Vorname".
            if all(" " in p for p in pieces if p):
                parts = pieces
    seen: list[str] = []
    for p in parts:
        name = " ".join(p.split()).strip(",")
        if name and name not in seen:
            seen.append(name)
    return seen


def guess_year(meta: dict, first_page: str) -> Optional[int]:
    """Jahr: Hinweise auf Seite 1 (©, „Published …“), sonst Erstellungsdatum."""
    limit = _dt.date.today().year + 1
    for rx in _YEAR_HINTS:
        for m in rx.finditer(first_page or ""):
            year = int(m.group(1))
            if year <= limit:
                return year
    created = meta.get("creationdate") or ""
    m = re.search(_YEAR, created)
    if m and int(m.group(1)) <= limit:
        return int(m.group(1))
    return None


def to_tags(raw: Optional[str]) -> list[str]:
    """Schlagwörter (``keywords``) als gültige Obsidian-Tags.

    Leerzeichen werden zu ``-``, unzulässige Zeichen entfallen, reine Zahlen
    sind in Obsidian keine Tags und werden übersprungen.
    """
    if not raw:
        return []
    tags: list[str] = []
    for part in re.split(r"[,;]", raw):
        tag = re.sub(r"\s+", "-", part.strip().lstrip("#"))
        tag = re.sub(r"[^\w\-/]", "", tag)
        if tag and not tag.isdigit() and tag not in tags:
            tags.append(tag)
    return tags


def normalize_metadata(meta: Optional[dict]) -> dict:
    """Metadaten beider Engines vereinheitlichen (Schlüssel klein, Werte str)."""
    out: dict[str, str] = {}
    for k, v in (meta or {}).items():
        if v is None:
            continue
        if isinstance(v, bytes):
            v = v.decode("utf-8", errors="ignore")
        out[str(k).lower()] = str(v).strip()
    return out


def _yaml_str(value: str) -> str:
    # JSON-Strings sind gültige YAML-Strings in doppelten Anführungszeichen.
    return json.dumps(value, ensure_ascii=False)


def _yaml_list(key: str, values: Iterable[str]) -> list[str]:
    values = list(values)
    if not values:
        return [f"{key}: []"]
    return [f"{key}:"] + [f"  - {_yaml_str(v)}" for v in values]


def build_frontmatter(
    meta: Optional[dict],
    first_page: str,
    *,
    fallback_title: str,
    title_hint: Optional[str] = None,
) -> str:
    """Erzeugt den YAML-Frontmatter-Block inklusive ``---``-Zeilen."""
    m = normalize_metadata(meta)
    year = guess_year(m, first_page)
    lines = ["---", f"title: {_yaml_str(guess_title(m, first_page, title_hint, fallback_title))}"]
    lines += _yaml_list("authors", split_authors(m.get("author")))
    lines.append(f"year: {year}" if year else "year:")
    lines += _yaml_list("tags", to_tags(m.get("keywords")))
    lines.append("---")
    return "\n".join(lines) + "\n"
