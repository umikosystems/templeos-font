"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

The 16 TempleOS colors, read from Adam/Gr/GrPalette.HC.

gr_palette_std holds 16 CBGR48 values. CBGR48 is "U16 b,g,r,pad", so in the
64-bit literal blue is the low 16 bits, then green, then red. The names and
their order come from Kernel/KernelA.HH (BLACK=0 ... WHITE=15).
"""

import re
from pathlib import Path

NAMES = ["BLACK", "BLUE", "GREEN", "CYAN", "RED", "PURPLE", "BROWN", "LTGRAY",
         "DKGRAY", "LTBLUE", "LTGREEN", "LTCYAN", "LTRED", "LTPURPLE", "YELLOW", "WHITE"]


def read_palette(path):
    """Return {name: (r, g, b)} with 8-bit channels."""
    raw = Path(path).read_text(encoding="latin-1")
    m = re.search(r"gr_palette_std\s*\[\s*COLORS_NUM\s*\]\s*=\s*\{(.*?)\}", raw, re.S)
    if not m:
        raise ValueError(f"{path}: gr_palette_std not found")
    values = [int(h, 16) for h in re.findall(r"0x([0-9A-Fa-f]+)", m.group(1))]
    if len(values) != 16:
        raise ValueError(f"{path}: expected 16 colors, found {len(values)}")
    out = {}
    for name, v in zip(NAMES, values):
        b, g, r = v & 0xFFFF, (v >> 16) & 0xFFFF, (v >> 32) & 0xFFFF
        out[name] = (r >> 8, g >> 8, b >> 8)
    return out


def hex_color(rgb):
    return "#%02X%02X%02X" % rgb
