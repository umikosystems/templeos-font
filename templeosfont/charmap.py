"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Which Unicode characters each TempleOS byte is reachable from.

TempleOS is not a Unicode system: text is bytes, drawn with the 256 glyphs of
sys_font_std. The font files map those bytes to Unicode like this:

* 0x20-0x7E: plain ASCII.
* 0x80-0xFE: code page 437, the old IBM PC set that the FreeDOS font (and so
  TempleOS) follows, with letters like Ç, box drawing and shading blocks.
* Every byte 0x00-0xFF is also at U+F000 + byte in the Private Use Area, so
  glyphs with no proper Unicode twin can still be typed. TempleOS's own
  box-drawing set (0x02-0x0D), the shifted space dot (0x1F, CH_SHIFT_SPACE)
  and the solid blocks at 0x7F and 0xFF are only reachable that way, because
  the same shapes already sit at their code page 437 places (0xC4, 0xCD, ...)
  or, for 0xFF, code page 437 means a no-break space.
"""

PUA_BASE = 0xF000

# TempleOS-only bytes whose shape is documented here for the README and the
# preview sheet. They map to the Private Use Area only.
TEMPLEOS_SPECIALS = {
    0x02: "single horizontal line (same shape as 0xC4)",
    0x03: "double horizontal line (same shape as 0xCD)",
    0x04: "single vertical line (same shape as 0xB3)",
    0x05: "double vertical line (same shape as 0xBA)",
    0x06: "single top-left corner (same shape as 0xDA)",
    0x07: "double top-left corner (same shape as 0xC9)",
    0x08: "single top-right corner (same shape as 0xBF)",
    0x09: "double top-right corner (same shape as 0xBB)",
    0x0A: "single bottom-left corner (same shape as 0xC0)",
    0x0B: "double bottom-left corner (same shape as 0xC8)",
    0x0C: "single bottom-right corner (same shape as 0xD9)",
    0x0D: "double bottom-right corner (same shape as 0xBC)",
    0x1F: "shifted space, drawn as a small dot (CH_SHIFT_SPACE)",
    0x7F: "solid block",
    0xFF: "solid block",
}


def unicode_for_byte(b):
    """Return the standard Unicode code points (not the PUA one) for byte b."""
    if 0x20 <= b <= 0x7E:
        cps = [b]
        if b == 0x20:
            cps.append(0x00A0)  # A no-break space looks like a space
        return cps
    if 0x80 <= b <= 0xFE:
        return [ord(bytes([b]).decode("cp437"))]
    return []


def build_cmap():
    """Return {code point: byte} for every mapped character."""
    cmap = {}
    for b in range(256):
        cmap[PUA_BASE + b] = b
        for cp in unicode_for_byte(b):
            cmap.setdefault(cp, b)
    return cmap


def glyph_name(b):
    """Readable, stable PostScript glyph name for byte b."""
    from fontTools.agl import UV2AGL

    cps = unicode_for_byte(b)
    if b == 0x20:
        return "space"
    if cps:
        cp = cps[0]
        return UV2AGL.get(cp, f"uni{cp:04X}")
    return f"templeos{b:02X}"
