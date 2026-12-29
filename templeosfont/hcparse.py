"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Read the TempleOS system font straight out of its HolyC source.

TempleOS keeps its 8x8 text font in Kernel/FontStd.HC as one array:

    U64 sys_font_std[256]= {
    0x0000000000000000,0x0000000000000000,
    ...
    };

Each character is one 64-bit number. The lowest byte is the top row and the
highest byte is the bottom row. Inside a row byte, bit 0 is the leftmost
pixel. That bit order comes from TempleOS itself: Kernel/Display.HC sends
every row through rev_bits_table before writing it to VGA memory, where the
highest bit is the leftmost pixel, and Adam/Gr/GrBitMap.HC reads row h of
character ch as byte FONT_HEIGHT*ch+h.

The comments after each line hold the raw character bytes, which include
'}', '/' and even line breaks, so the parser only takes the 16-digit hex
numbers between the opening brace and the closing "};" line.
"""

import re
from pathlib import Path

FONT_WIDTH = 8
FONT_HEIGHT = 8
GLYPH_COUNT = 256

_DECL = re.compile(rb"U64\s+sys_font_std\s*\[\s*256\s*\]\s*=\s*\{")
_HEX = re.compile(rb"0x([0-9A-Fa-f]{16})")


def read_values(path):
    """Return the 256 U64 values of sys_font_std from FontStd.HC."""
    raw = Path(path).read_bytes()
    m = _DECL.search(raw)
    if not m:
        raise ValueError(f"{path}: no 'U64 sys_font_std[256]= {{' found")
    end = raw.find(b"\n};", m.end())
    if end < 0:
        raise ValueError(f"{path}: no closing '}};' line found")
    values = [int(h, 16) for h in _HEX.findall(raw[m.end():end])]
    if len(values) != GLYPH_COUNT:
        raise ValueError(f"{path}: expected {GLYPH_COUNT} glyphs, found {len(values)}")
    return values


def value_to_rows(value):
    """Turn one U64 into 8 rows (top first) of 8 booleans (left first)."""
    rows = []
    for r in range(FONT_HEIGHT):
        byte = (value >> (8 * r)) & 0xFF
        rows.append([bool(byte >> x & 1) for x in range(FONT_WIDTH)])
    return rows


def rows_to_value(rows):
    """Inverse of value_to_rows, used by the round-trip checks."""
    value = 0
    for r, row in enumerate(rows):
        byte = 0
        for x, on in enumerate(row):
            if on:
                byte |= 1 << x
        value |= byte << (8 * r)
    return value


def read_glyphs(path):
    """Return a list of 256 bitmaps, each 8 rows of 8 booleans."""
    return [value_to_rows(v) for v in read_values(path)]


def ascii_art(rows, on="#", off="."):
    return "\n".join("".join(on if p else off for p in row) for row in rows)
