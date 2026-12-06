"""Erzeugt das Programm-Icon (Pixelart) ohne Fremdbibliotheken.

Motiv: das Markdown-Zeichen "M" mit Download-Pfeil, in den Farben der
Splash-Grafik. Gezeichnet auf einem 16x16-Raster und pixelgenau (ohne
Weichzeichnen) auf alle Größen hochskaliert.

Ausgabe in src/themisto/resources/:
  icons/icon-16.png … icon-256.png   Fenster- und Taskleisten-Icon (Qt, Linux)
  icon.ico                            Windows-Executable (alle Größen in einer Datei)

Aufruf:  python scripts/gen_icon.py
"""
import os
import struct
import zlib

GRID = [
    "..OOOOOOOOOOOO..",
    ".OBBBBBBBBBBBBO.",
    "OBBAABBBBBBAABBO",
    "OBBAAABBBBAAABBO",
    "OBBAABABBABAABBO",
    "OBBAABBAABBAABBO",
    "OBBAABBBBBBAABBO",
    "OBBBBBBYYBBBBBBO",
    "OBBBBBBYYBBBBBBO",
    "OBBBBBBYYBBBBBBO",
    "OBBBBBBYYBBBBBBO",
    "OBBBBYYYYYYBBBBO",
    "OBBBBBYYYYBBBBBO",
    "OBBBBBBYYBBBBBBO",
    ".OBBBBBBBBBBBBO.",
    "..OOOOOOOOOOOO..",
]

COLORS = {
    ".": (0, 0, 0, 0),            # transparent
    "O": (86, 120, 194, 255),     # Rand (dunkles Blau)
    "B": (31, 36, 48, 255),       # Hintergrund
    "A": (122, 162, 247, 255),    # "M" (Akzent-Blau)
    "Y": (224, 175, 104, 255),    # Pfeil (Gelb)
}

SIZES = [16, 24, 32, 48, 64, 128, 256]


def render(size: int) -> list[list[tuple]]:
    """Rastert das 16x16-Motiv per Nearest-Neighbor auf ``size`` Pixel."""
    n = len(GRID)
    return [
        [COLORS[GRID[y * n // size][x * n // size]] for x in range(size)]
        for y in range(size)
    ]


def png_bytes(pixels: list[list[tuple]]) -> bytes:
    h, w = len(pixels), len(pixels[0])

    def chunk(typ: bytes, data: bytes) -> bytes:
        c = typ + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    raw = bytearray()
    for row in pixels:
        raw.append(0)
        for r, g, b, a in row:
            raw += bytes((r, g, b, a))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def bmp_icon_bytes(pixels: list[list[tuple]]) -> bytes:
    """32-Bit-DIB für einen ICO-Eintrag (klassisches Format für kleine Größen)."""
    h, w = len(pixels), len(pixels[0])
    xor = bytearray()
    for row in reversed(pixels):  # DIB ist von unten nach oben gespeichert
        for r, g, b, a in row:
            xor += bytes((b, g, r, a))
    row_bytes = ((w + 31) // 32) * 4
    mask = bytearray()
    for row in reversed(pixels):
        bits = bytearray(row_bytes)
        for x, (_r, _g, _b, a) in enumerate(row):
            if a == 0:
                bits[x // 8] |= 0x80 >> (x % 8)
        mask += bits
    header = struct.pack(
        "<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, len(xor) + len(mask), 0, 0, 0, 0
    )
    return header + bytes(xor) + bytes(mask)


def ico_bytes(images: dict[int, list[list[tuple]]]) -> bytes:
    """ICO mit mehreren Größen: 256 px als PNG, kleinere als DIB."""
    entries, blobs = [], []
    offset = 6 + 16 * len(images)
    for size in sorted(images):
        data = png_bytes(images[size]) if size >= 256 else bmp_icon_bytes(images[size])
        dim = 0 if size >= 256 else size  # 0 bedeutet 256 im ICO-Format
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        blobs.append(data)
        offset += len(data)
    return struct.pack("<HHH", 0, 1, len(images)) + b"".join(entries) + b"".join(blobs)


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    res = os.path.join(root, "src", "themisto", "resources")
    icons_dir = os.path.join(res, "icons")
    os.makedirs(icons_dir, exist_ok=True)

    images = {s: render(s) for s in SIZES}
    for s, px in images.items():
        with open(os.path.join(icons_dir, f"icon-{s}.png"), "wb") as f:
            f.write(png_bytes(px))
    with open(os.path.join(res, "icon.ico"), "wb") as f:
        f.write(ico_bytes(images))
    print("Icons geschrieben nach", res)
