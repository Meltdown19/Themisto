"""Erzeugt src/themisto/resources/splash.png (Pixelart) ohne Fremdbibliotheken.

Reines stdlib (zlib + struct). Motiv passend zur Markdown-Konvertierung:
ein Quelldokument, ein grüner Konvertierungspfeil und ein Markdown-Zieldokument
mit pixeligem "M" und Download-Pfeil. Dark-Theme-Palette passend zur GUI.

Aufruf:  python scripts/gen_splash.py
"""
import os
import struct
import zlib

W, H = 480, 260

BG       = (24, 26, 33, 255)
BG2      = (30, 33, 42, 255)
DOC      = (236, 239, 244, 255)
DOC_SH   = (197, 203, 214, 255)
INK      = (59, 66, 82, 255)
ACCENT   = (122, 162, 247, 255)
ACCENT_D = (86, 120, 194, 255)
GREEN    = (158, 206, 106, 255)
YELLOW   = (224, 175, 104, 255)

canvas = [[BG for _ in range(W)] for _ in range(H)]


def px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        canvas[y][x] = c


def block(x, y, w, h, c):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            px(xx, yy, c)


def rect_outline(x, y, w, h, c, t=2):
    block(x, y, w, t, c)
    block(x, y + h - t, w, t, c)
    block(x, y, t, h, c)
    block(x + w - t, y, t, h, c)


for by in range(0, H, 8):
    for bx in range(0, W, 8):
        if ((bx // 8) + (by // 8)) % 2 == 0:
            block(bx, by, 8, 8, BG2)

# linkes Quelldokument
dx, dy, dw, dh = 48, 60, 120, 150
block(dx + 6, dy + 6, dw, dh, DOC_SH)
block(dx, dy, dw, dh, DOC)
for i in range(22):
    block(dx + dw - 22 + i, dy, 22 - i, i, BG2)
for i, ly in enumerate(range(dy + 28, dy + dh - 14, 16)):
    ll = dw - 24 if i % 3 != 2 else dw - 60
    block(dx + 14, ly, ll, 6, INK)

# Konvertierungspfeil
ax = 190
ay = H // 2
block(ax, ay - 8, 56, 16, GREEN)
for i in range(22):
    block(ax + 56 + i, ay - 22 + i, 2, (22 - i) * 2, GREEN)

# rechtes Markdown-Zieldokument
mx, my, mw, mh = 300, 60, 132, 150
block(mx + 6, my + 6, mw, mh, DOC_SH)
block(mx, my, mw, mh, (40, 44, 55, 255))
rect_outline(mx, my, mw, mh, ACCENT_D, 4)

bx0, by0 = mx + 22, my + 40
block(bx0, by0, 10, 60, ACCENT)
block(bx0 + 58, by0, 10, 60, ACCENT)
for i in range(6):
    block(bx0 + 10 + i * 6, by0 + i * 6, 10, 10, ACCENT)
    block(bx0 + 58 - 10 - i * 6, by0 + i * 6, 10, 10, ACCENT)

vx, vy = mx + 58, my + 108
block(vx, vy, 8, 22, YELLOW)
for i in range(5):
    block(vx - i * 4, vy + 22 - i * 4 - 4, 8 + i * 8, 4, YELLOW)

rect_outline(0, 0, W, H, (58, 64, 82, 255), 4)


def write_png(path, pixels, width, height):
    def chunk(typ, data):
        c = typ + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xffffffff)

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            r, g, b, a = pixels[y][x]
            raw += bytes((r, g, b, a))
    comp = zlib.compress(bytes(raw), 9)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", comp))
        f.write(chunk(b"IEND", b""))


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(here, "src", "themisto", "resources")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "splash.png")
    write_png(out, canvas, W, H)
    print("splash.png geschrieben:", out, f"({W}x{H})")
