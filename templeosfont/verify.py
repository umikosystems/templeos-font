"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

templeosfont/verify.py
The font checks

Check every generated file of the exact font against TempleOS's own bitmaps.

Four independent checks, each over all 256 glyphs:

1. Round trip: the parsed bitmaps turn back into the exact U64 values in FontStd.HC.
2. Outlines: for every TTF and OTF glyph, each pixel center of the 8x8 cell is tested
   against the outline with the nonzero winding rule, and the space between pixels is
   tested too, so a shape that is right at the centers but too big or small still
   fails.
3. FreeType: Pillow's FreeType renderer draws each character through the font's
   character map at 8, 16, 24 and 32 pixels, with and without antialiasing, and the
   picture must equal the bitmap scaled up, with no grey pixels at all.
4. Bitmap formats: the BDF and PSF2 files are read back and compared.

While they run, a progress bar in the style of a TempleOS window (blue on white, drawn
with the font's own block characters) shows how far along the build is.
"""

import os
import struct
import sys

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

from . import hcparse
from .fontbuild import PSF2_HAS_UNICODE_TABLE, PSF2_MAGIC, PUA_BASE, build_cmap


class Progress:
    """
    One-line progress bar in the terminal, blue on white like a TempleOS window
    """

    def __init__(self, total, colors, width=32):
        self.total, self.width, self.done = total, width, 0
        self.shown = None
        self.tty = sys.stdout.isatty()
        color = self.tty and "NO_COLOR" not in os.environ
        self.style = (
            _ansi(colors["BLUE"], colors["WHITE"]) if color else "",
            "\033[0m" if color else "",
        )
        self.fail_style = _ansi(colors["LTRED"], None) if color else ""

    def step(self, label, n=1):
        """
        Add n units of work and redraw when the label or percent changed
        """

        self.done = min(self.total, self.done + n)
        pct = self.done * 100 // self.total
        fill = self.done * self.width // self.total

        if self.tty and (label, pct) != self.shown:
            self.shown = (label, pct)
            bar = "\u2588" * fill + "\u2591" * (self.width - fill)
            line = f" {bar} {pct:3d}%  {label:<40.40}"
            sys.stdout.write(f"\r{self.style[0]}{line}{self.style[1]}")
            sys.stdout.flush()

    def finish(self, label, failures):
        """
        Fill the bar, then list every failed check under it
        """

        self.done = self.total - 1
        self.step(label)

        if self.tty:
            sys.stdout.write("\n")

        for name, problems in failures:
            print(
                f"{self.fail_style}FAIL {name}: {len(problems)} problem(s){self.style[1]}"
            )

            for p in problems[:20]:
                print(f"     {p}")


def _ansi(fg, bg):
    code = "\033[38;2;%d;%d;%dm" % fg

    if bg:
        code += "\033[48;2;%d;%d;%dm" % bg

    return code


def check_round_trip(values, glyphs):
    return [
        f"byte 0x{b:02X}"
        for b in range(256)
        if hcparse.rows_to_value(glyphs[b]) != values[b]
    ]


def check_outlines(font_path, glyphs, ascent_px, tick=lambda: None):
    font = TTFont(font_path)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    px = font["head"].unitsPerEm // rows
    problems = []

    def inside(name, x, y):
        pen = PointInsidePen(gs, (x, y), evenOdd=False)
        gs[name].draw(pen)

        return pen.getResult()

    for b in range(256):
        name = cmap[PUA_BASE + b]

        for r in range(rows):
            for c in range(cols):
                x = c * px
                y = (ascent_px - 1 - r) * px
                # Center plus four points near the corners, inside the pixel
                pts = [
                    (x + px // 2, y + px // 2),
                    (x + 3, y + 3),
                    (x + px - 3, y + 3),
                    (x + 3, y + px - 3),
                    (x + px - 3, y + px - 3),
                ]

                if any(inside(name, *p) != glyphs[b][r][c] for p in pts):
                    problems.append(f"byte 0x{b:02X} pixel row {r} col {c}")

        if font["hmtx"][name][0] != cols * px:
            problems.append(f"byte 0x{b:02X} advance {font['hmtx'][name][0]}")

        tick()

    # The character map must reach the right glyph for every standard code point
    for cp, b in build_cmap().items():
        if cmap.get(cp) != cmap[PUA_BASE + b]:
            problems.append(f"U+{cp:04X} maps to {cmap.get(cp)}")

    return problems


def check_freetype(
    font_path, glyphs, ascent_px, sizes=(8, 16, 24, 32), tick=lambda: None
):
    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    problems = []

    for size in sizes:
        s = size // rows
        w, h = cols * s + 4 * s, rows * s + 4 * s
        font = ImageFont.truetype(str(font_path), size)

        for mode in ("1", "L"):
            for b in range(256):
                img = Image.new("L", (w, h), 0)
                d = ImageDraw.Draw(img)
                d.fontmode = mode
                d.text(
                    (2 * s, 2 * s + ascent_px * s),
                    chr(PUA_BASE + b),
                    font=font,
                    fill=255,
                    anchor="ls",
                )
                grey = 0
                wrong = None

                for r in range(h):
                    for c in range(w):
                        v = img.getpixel((c, r))
                        gr, gc = (r - 2 * s) // s, (c - 2 * s) // s
                        want = (
                            255
                            if 0 <= gr < rows and 0 <= gc < cols and glyphs[b][gr][gc]
                            else 0
                        )

                        if v not in (0, 255):
                            grey += 1
                        elif v != want:
                            wrong = f"pixel ({c},{r}) is {v}, expected {want}"
                            break

                    if wrong:
                        break

                if wrong:
                    problems.append(
                        f"{size}px {'aa' if mode == 'L' else 'mono'} byte 0x{b:02X} {wrong}"
                    )

                if grey:
                    problems.append(f"{size}px byte 0x{b:02X} has {grey} grey pixels")

                tick()

    return problems


def read_bdf(path):
    """
    Return {code point: bitmap} from a BDF written by fontbuild.write_bdf
    """

    out = {}
    cp, w, rows, in_bitmap = None, None, [], False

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


def read_psf2(path):
    """
    Return (glyph bitmaps, {code point: glyph index}) from a PSF2 file
    """

    raw = path.read_bytes()
    magic, _, hsize, flags, n, size, h, w = struct.unpack_from("<IIIIIIII", raw)

    if magic != PSF2_MAGIC:
        raise ValueError(f"{path}: not a PSF2 file")

    bpr = (w + 7) // 8
    glyphs = [
        [
            [
                bool(raw[hsize + i * size + r * bpr + x // 8] & (0x80 >> (x % 8)))
                for x in range(w)
            ]
            for r in range(h)
        ]
        for i in range(n)
    ]
    uni = {}

    if flags & PSF2_HAS_UNICODE_TABLE:
        pos = hsize + n * size

        for i in range(n):
            end = raw.index(b"\xff", pos)

            for ch in raw[pos:end].decode("utf-8"):
                uni[ord(ch)] = i

            pos = end + 1

    return glyphs, uni


def check_bdf(path, glyphs):
    got = read_bdf(path)
    cmap = build_cmap()
    problems = [
        f"U+{cp:04X} (byte 0x{b:02X})"
        for cp, b in cmap.items()
        if got.get(cp) != glyphs[b]
    ]

    if len(got) != len(cmap):
        problems.append(f"{len(got)} characters, expected {len(cmap)}")

    return problems


def check_psf(path, glyphs):
    got, uni = read_psf2(path)
    problems = [f"glyph 0x{b:02X}" for b in range(256) if got[b] != glyphs[b]]
    problems += [
        f"U+{cp:04X} maps to {uni.get(cp)}"
        for cp, b in build_cmap().items()
        if uni.get(cp) != b
    ]

    return problems


def check_halo(paths):
    """
    The TempleOS Halo TTF and OTF load and hold .notdef plus all 256 glyphs
    """

    problems = []

    for kind in ("ttf", "otf"):
        try:
            count = len(TTFont(paths[kind]).getGlyphOrder())

            if count != 257:
                problems.append(f"{paths[kind].name}: {count} glyphs")
        except Exception as e:  # noqa: BLE001
            problems.append(f"{paths[kind].name}: {e}")

    return problems
