"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Write the exact 8x8 bitmaps as BDF (X11 and bitmap-font tools) and PSF2
(the Linux text console, loaded with setfont)
"""

import struct
from . import charmap

PSF2_MAGIC = 0x864AB572
PSF2_HAS_UNICODE_TABLE = 0x01


def write_bdf(path, glyphs, family, ascent_px, version, copyright_text):
    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    descent = rows - ascent_px
    cmap = charmap.build_cmap()
    # One BDF glyph per code point; BDF has no shared glyphs
    entries = sorted(cmap.items())
    lines = [
        "STARTFONT 2.1",
        f"FONT -TempleOS-{family}-Medium-R-Normal--{rows}-{rows * 10}-75-75-C-{cols * 10}-ISO10646-1",
        f"SIZE {rows} 75 75",
        f"FONTBOUNDINGBOX {cols} {rows} 0 {-descent}",
        "STARTPROPERTIES 14",
        'FOUNDRY "TempleOS"',
        f'FAMILY_NAME "{family}"',
        'WEIGHT_NAME "Medium"',
        'SLANT "R"',
        'SETWIDTH_NAME "Normal"',
        f"PIXEL_SIZE {rows}",
        f"POINT_SIZE {rows * 10}",
        'SPACING "C"',
        f"AVERAGE_WIDTH {cols * 10}",
        'CHARSET_REGISTRY "ISO10646"',
        'CHARSET_ENCODING "1"',
        f"FONT_ASCENT {ascent_px}",
        f"FONT_DESCENT {descent}",
        f'COPYRIGHT "{copyright_text}"',
        "ENDPROPERTIES",
        f"CHARS {len(entries)}",
    ]
    for cp, b in entries:
        lines += [
            f"STARTCHAR {charmap.glyph_name(b)}_U{cp:04X}",
            f"ENCODING {cp}",
            f"SWIDTH {1000 * cols // rows} 0",
            f"DWIDTH {cols} 0",
            f"BBX {cols} {rows} 0 {-descent}",
            "BITMAP",
        ]
        for row in glyphs[b]:
            byte = 0
            for x, on in enumerate(row):
                if on:
                    byte |= 0x80 >> x  # BDF rows are most significant bit first
            lines.append(f"{byte:02X}")
        lines.append("ENDCHAR")
    lines.append("ENDFONT")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def write_psf2(path, glyphs):
    """PSF2 with all 256 glyphs in TempleOS byte order and a Unicode table."""
    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    bytes_per_row = (cols + 7) // 8
    header = struct.pack(
        "<IIIIIIII", PSF2_MAGIC, 0, 32, PSF2_HAS_UNICODE_TABLE, 256,
        rows * bytes_per_row, rows, cols,
    )
    data = bytearray()
    for g in glyphs:
        for row in g:
            byte = 0
            for x, on in enumerate(row):
                if on:
                    byte |= 0x80 >> x
            data.append(byte)
    table = bytearray()
    for b in range(256):
        for cp in charmap.unicode_for_byte(b) + [charmap.PUA_BASE + b]:
            table += chr(cp).encode("utf-8")
        table.append(0xFF)  # End of this glyph's list
    path.write_bytes(header + bytes(data) + bytes(table))


def read_psf2(path):
    """Return (glyph bitmaps, {code point: glyph index}) from a PSF2 file."""
    raw = path.read_bytes()
    magic, _, hsize, flags, n, size, h, w = struct.unpack_from("<IIIIIIII", raw)
    assert magic == PSF2_MAGIC
    bpr = (w + 7) // 8
    glyphs = []
    for i in range(n):
        base = hsize + i * size
        glyphs.append([[bool(raw[base + r * bpr + x // 8] & (0x80 >> (x % 8)))
                        for x in range(w)] for r in range(h)])
    uni = {}
    if flags & PSF2_HAS_UNICODE_TABLE:
        pos = hsize + n * size
        for i in range(n):
            end = raw.index(b"\xff", pos)
            for ch in raw[pos:end].decode("utf-8"):
                uni[ord(ch)] = i
            pos = end + 1
    return glyphs, uni


def read_bdf(path):
    """Return {code point: bitmap} from a BDF written by write_bdf."""
    out = {}
    cp, rows, in_bitmap = None, [], False
    w = None
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("ENCODING"):
            cp = int(line.split()[1])
        elif line.startswith("BBX"):
            w = int(line.split()[1])
        elif line == "BITMAP":
            in_bitmap, rows = True, []
        elif line == "ENDCHAR":
            out[cp] = rows
            in_bitmap = False
        elif in_bitmap:
            v = int(line, 16)
            rows.append([bool(v & (0x80 >> x)) for x in range(w)])
    return out
