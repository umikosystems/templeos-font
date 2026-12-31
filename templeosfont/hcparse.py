"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

templeosfont/hcparse.py
Reading the HolyC source

Read the TempleOS system font and color palette straight out of their HolyC source.

TempleOS keeps its 8x8 text font in Kernel/FontStd.HC as one array:

    U64 sys_font_std[256]= {
    0x0000000000000000,0x0000000000000000,
    ...
    };

Each character is one 64-bit number. The lowest byte is the top row and the highest byte
is the bottom row. Inside a row byte, bit 0 is the leftmost pixel. That bit order comes
from TempleOS itself: Kernel/Display.HC sends every row through rev_bits_table before
writing it to VGA memory, where the highest bit is the leftmost pixel, and
Adam/Gr/GrBitMap.HC reads row h of character ch as byte FONT_HEIGHT*ch+h.

The comments after each line hold the raw character bytes, which include '}', '/' and
even line breaks, so the parser only takes the 16-digit hex numbers between the opening
brace and the closing "};" line.

The 16 colors come from gr_palette_std in Adam/Gr/GrPalette.HC. Each is a CBGR48 value,
which is "U16 b,g,r,pad", so in the 64-bit literal blue is the low 16 bits, then green,
then red. The names and their order come from Kernel/KernelA.HH (BLACK=0 ... WHITE=15).
"""

import re
from pathlib import Path

FONT_WIDTH = 8
FONT_HEIGHT = 8
GLYPH_COUNT = 256

COLOR_NAMES = [
    "BLACK",
    "BLUE",
    "GREEN",
    "CYAN",
    "RED",
    "PURPLE",
    "BROWN",
    "LTGRAY",
    "DKGRAY",
    "LTBLUE",
    "LTGREEN",
    "LTCYAN",
    "LTRED",
    "LTPURPLE",
    "YELLOW",
    "WHITE",
]

_DECL = re.compile(rb"U64\s+sys_font_std\s*\[\s*256\s*\]\s*=\s*\{")
_HEX = re.compile(rb"0x([0-9A-Fa-f]{16})")


def read_values(path):
    """
    Return the 256 U64 values of sys_font_std from FontStd.HC
    """

    raw = Path(path).read_bytes()
    m = _DECL.search(raw)

    if not m:
        raise ValueError(f"{path}: no 'U64 sys_font_std[256]= {{' found")

    end = raw.find(b"\n};", m.end())

    if end < 0:
        raise ValueError(f"{path}: no closing '}};' line found")

    values = [int(h, 16) for h in _HEX.findall(raw[m.end() : end])]

    if len(values) != GLYPH_COUNT:
        raise ValueError(f"{path}: expected {GLYPH_COUNT} glyphs, found {len(values)}")

    return values


def value_to_rows(value):
    """
    Turn one U64 into 8 rows (top first) of 8 booleans (left first)
    """

    rows = []

    for r in range(FONT_HEIGHT):
        byte = (value >> (8 * r)) & 0xFF
        rows.append([bool(byte >> x & 1) for x in range(FONT_WIDTH)])

    return rows


def rows_to_value(rows):
    """
    Inverse of value_to_rows, used by the round-trip check
    """

    value = 0

    for r, row in enumerate(rows):
        for x, on in enumerate(row):
            if on:
                value |= 1 << (8 * r + x)

    return value


def read_glyphs(path):
    """
    Return a list of 256 bitmaps, each 8 rows of 8 booleans
    """

    return [value_to_rows(v) for v in read_values(path)]


def read_palette(path):
    """
    Return {name: (r, g, b)} with 8-bit channels
    """

    raw = Path(path).read_text(encoding="latin-1")
    m = re.search(r"gr_palette_std\s*\[\s*COLORS_NUM\s*\]\s*=\s*\{(.*?)\}", raw, re.S)

    if not m:
        raise ValueError(f"{path}: gr_palette_std not found")

    values = [int(h, 16) for h in re.findall(r"0x([0-9A-Fa-f]+)", m.group(1))]

    if len(values) != 16:
        raise ValueError(f"{path}: expected 16 colors, found {len(values)}")

    colors = {}

    for name, v in zip(COLOR_NAMES, values):
        b, g, r = v & 0xFFFF, (v >> 16) & 0xFFFF, (v >> 32) & 0xFFFF
        colors[name] = (r >> 8, g >> 8, b >> 8)

    return colors
