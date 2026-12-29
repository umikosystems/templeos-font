"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Check every generated file of the exact font against TempleOS's own bitmaps.

Four independent checks, each over all 256 glyphs:

1. Round trip: the parsed bitmaps turn back into the exact U64 values in
   FontStd.HC.
2. Outlines: for every TTF and OTF glyph, each pixel center of the 8x8 cell
   is tested against the outline with the nonzero winding rule, and the
   space between pixels is tested too, so a shape that is right at the
   centers but too big or small still fails.
3. FreeType: Pillow's FreeType renderer draws each character through the
   font's character map at 8, 16, 24 and 32 pixels, with and without
   antialiasing, and the picture must equal the bitmap scaled up, with no
   grey pixels at all.
4. Bitmap formats: the BDF and PSF2 files are read back and compared.
"""

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

from . import bitmapfonts, charmap, hcparse


class Report:
    def __init__(self):
        self.lines = []
        self.failures = 0

    def check(self, name, problems):
        if problems:
            self.failures += len(problems)
            self.lines.append(f"FAIL  {name}: {len(problems)} problem(s)")
            self.lines += [f"        {p}" for p in problems[:20]]
        else:
            self.lines.append(f"PASS  {name}")

    @property
    def ok(self):
        return self.failures == 0

    def text(self):
        return "\n".join(self.lines) + "\n"


def check_round_trip(values, glyphs):
    return [f"byte 0x{b:02X}" for b in range(256)
            if hcparse.rows_to_value(glyphs[b]) != values[b]]


def _sample(glyph_set, name, x, y):
    pen = PointInsidePen(glyph_set, (x, y), evenOdd=False)
    glyph_set[name].draw(pen)
    return pen.getResult()


def check_outlines(font_path, glyphs, ascent_px):
    font = TTFont(font_path)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upm = font["head"].unitsPerEm
    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    px = upm // rows
    problems = []
    for b in range(256):
        name = cmap[charmap.PUA_BASE + b]
        bm = glyphs[b]
        for r in range(rows):
            for c in range(cols):
                x = c * px
                y = (ascent_px - 1 - r) * px
                # Center plus four points near the corners, inside the pixel
                pts = [(x + px // 2, y + px // 2), (x + 3, y + 3),
                       (x + px - 3, y + 3), (x + 3, y + px - 3), (x + px - 3, y + px - 3)]
                got = [_sample(gs, name, *p) for p in pts]
                if any(g != bm[r][c] for g in got):
                    problems.append(f"byte 0x{b:02X} pixel row {r} col {c}")
        if font["hmtx"][name][0] != cols * px:
            problems.append(f"byte 0x{b:02X} advance {font['hmtx'][name][0]}")
    # The character map must reach the right glyph for every standard code point
    for cp, b in charmap.build_cmap().items():
        if cmap.get(cp) != cmap[charmap.PUA_BASE + b]:
            problems.append(f"U+{cp:04X} maps to {cmap.get(cp)}")
    return problems


def check_freetype(font_path, glyphs, ascent_px, sizes=(8, 16, 24, 32)):
    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    problems = []
    for size in sizes:
        s = size // rows
        for mode in ("1", "L"):
            font = ImageFont.truetype(str(font_path), size)
            for b in range(256):
                img = Image.new("L", (cols * s + 4 * s, rows * s + 4 * s), 0)
                d = ImageDraw.Draw(img)
                d.fontmode = mode
                d.text((2 * s, 2 * s + ascent_px * s), chr(charmap.PUA_BASE + b),
                       font=font, fill=255, anchor="ls")
                grey = 0
                for r in range(rows * s + 4 * s):
                    for c in range(cols * s + 4 * s):
                        v = img.getpixel((c, r))
                        gr, gc = (r - 2 * s) // s, (c - 2 * s) // s
                        inside = 0 <= gr < rows and 0 <= gc < cols
                        want = 255 if inside and glyphs[b][gr][gc] else 0
                        if v not in (0, 255):
                            grey += 1
                        elif v != want:
                            problems.append(
                                f"{size}px {'aa' if mode == 'L' else 'mono'} byte 0x{b:02X} "
                                f"pixel ({c},{r}) is {v}, expected {want}")
                            break
                    else:
                        continue
                    break
                if grey:
                    problems.append(f"{size}px byte 0x{b:02X} has {grey} grey pixels")
    return problems


def check_bdf(path, glyphs):
    got = bitmapfonts.read_bdf(path)
    problems = []
    for cp, b in charmap.build_cmap().items():
        if got.get(cp) != glyphs[b]:
            problems.append(f"U+{cp:04X} (byte 0x{b:02X})")
    if len(got) != len(charmap.build_cmap()):
        problems.append(f"{len(got)} characters, expected {len(charmap.build_cmap())}")
    return problems


def check_psf(path, glyphs):
    got, uni = bitmapfonts.read_psf2(path)
    problems = [f"glyph 0x{b:02X}" for b in range(256) if got[b] != glyphs[b]]
    for cp, b in charmap.build_cmap().items():
        if uni.get(cp) != b:
            problems.append(f"U+{cp:04X} maps to {uni.get(cp)}")
    return problems
