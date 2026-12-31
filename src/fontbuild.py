"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

src/fontbuild.py
Building the font files

Build every font file from the pixel glyphs: TTF, OTF, WOFF and WOFF2 with fontTools,
and the BDF and PSF2 bitmap fonts written directly.

TempleOS is not a Unicode system. Its text is bytes, drawn with the 256 glyphs of
sys_font_std, so the font files map those bytes to Unicode like this:

* 0x20-0x7E: plain ASCII.
* 0x80-0xFE: code page 437, the old IBM PC set that the FreeDOS font (and so
  TempleOS) follows, with letters like Ç, box drawing and shading blocks.
* Every byte 0x00-0xFF is also at U+F000 + byte in the Private Use Area, so glyphs
  with no proper Unicode twin can still be typed. TempleOS's own box-drawing set
  (0x02-0x0D), the shifted space dot (0x1F, CH_SHIFT_SPACE) and the solid blocks at
  0x7F and 0xFF are only reachable that way, because the same shapes already sit at
  their code page 437 places (0xC4, 0xCD, ...) or, for 0xFF, code page 437 means a
  no-break space.

Outlines are the union of each glyph's pixel squares, traced into closed contours so
the font has no overlapping shapes. Contours go clockwise around filled areas and
counterclockwise around holes, which is what TrueType expects. CFF (OTF) wants the
opposite, so the OTF builder reverses them. TempleOS Halo rounds every corner with a
quadratic curve whose control point is the original corner, which keeps the pixel look
but makes it softer.
"""

import struct
from dataclasses import dataclass

from fontTools.agl import UV2AGL
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.timeTools import timestampFromString
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram

PUA_BASE = 0xF000
PSF2_MAGIC = 0x864AB572
PSF2_HAS_UNICODE_TABLE = 0x01

# Directions on the lattice, y pointing up
RIGHT, UP, LEFT, DOWN = (1, 0), (0, 1), (-1, 0), (0, -1)


@dataclass
class FontSpec:
    family: str
    style: str  # Subfamily, e.g. "Regular"
    version: str
    glyphs: list  # 256 bitmaps (rows top first), all the same size
    pixel: int  # Font units per bitmap pixel
    ascent_px: int  # Bitmap rows above the baseline
    advance_px: int  # Advance width in bitmap pixels
    convex_radius: int = 0  # Rounding of outward corners, in font units
    concave_radius: int = 0  # Rounding of inward corners, in font units
    proportional: bool = False
    side_bearing: int = 0  # Font units
    space_px: int = 0  # Advance of blank glyphs, in bitmap pixels
    copyright: str = "Terry A. Davis"
    description: str = "A system font created for the operating system TempleOS, created by Terry A. Davis. Font generator created by Umiko Systems (https://github.com/umikosystems/templeos-font)."
    license: str = "Public Domain"
    designer: str = ""

    @property
    def rows(self):
        return len(self.glyphs[0])

    @property
    def upm(self):
        return self.pixel * self.rows

    @property
    def ps_name(self):
        return f"{self.family}-{self.style}".replace(" ", "")


def unicode_for_byte(b):
    """
    Return the standard Unicode code points (not the PUA one) for byte b
    """

    if 0x20 <= b <= 0x7E:
        # A no-break space looks like a space
        return [b, 0x00A0] if b == 0x20 else [b]

    if 0x80 <= b <= 0xFE:
        return [ord(bytes([b]).decode("cp437"))]

    return []


def build_cmap():
    """Return {code point: byte} for every mapped character"""
    cmap = {}

    for b in range(256):
        cmap[PUA_BASE + b] = b

        for cp in unicode_for_byte(b):
            cmap.setdefault(cp, b)

    return cmap


def glyph_name(b):
    """
    Readable, stable PostScript glyph name for byte b
    """

    if b == 0x20:
        return "space"

    cps = unicode_for_byte(b)

    if cps:
        return UV2AGL.get(cps[0], f"uni{cps[0]:04X}")

    return f"templeos{b:02X}"


def trace(bitmap, join_diagonals=True):
    """
    Trace a bitmap (rows top first) into lattice polygons.

    Returns a list of contours, each a list of (x, y) lattice corners with y pointing
    up and y=0 at the bottom of the grid. Collinear points are removed, so every point
    is a real corner.

    Where two pixels touch only at a corner, join_diagonals=True turns into the
    neighbor so both end up in one contour. The exact font needs this: FreeType 2.14
    (the version in current Pillow) moved a whole row of pixels when two separate
    contours met at a single corner, for example the accent and body of â. The rounded
    style passes False, which keeps the two pixels as separate shapes so their rounded
    corners pull apart cleanly.
    """
    left = lambda d: (-d[1], d[0])
    right = lambda d: (d[1], -d[0])
    first, last = (left, right) if join_diagonals else (right, left)
    h = len(bitmap)
    edges = {}

    def add(p, d):
        q = (p[0] + d[0], p[1] + d[1])
        back = (-d[0], -d[1])

        if back in edges.get(q, []):
            edges[q].remove(back)  # A shared edge between two pixels cancels out
        else:
            edges.setdefault(p, []).append(d)

    for r, row in enumerate(bitmap):
        for c, on in enumerate(row):
            # Clockwise square, up, right, down, left
            if on:
                y = h - 1 - r
                add((c, y), UP)
                add((c, y + 1), RIGHT)
                add((c + 1, y + 1), DOWN)
                add((c + 1, y), LEFT)

    contours = []

    while True:
        start = next((p for p, ds in sorted(edges.items()) if ds), None)

        if start is None:
            break

        d = edges[start].pop(0)
        pts = [start]
        p = (start[0] + d[0], start[1] + d[1])

        # Every corner has as many edges in as out, so the walk always gets back to
        # the start as one closed loop
        while p != start:
            outs = edges.get(p, [])

            for cand in (first(d), d, last(d)):
                if cand in outs:
                    outs.remove(cand)
                    d = cand
                    break
            else:
                raise RuntimeError("open contour while tracing")

            pts.append(p)
            p = (p[0] + d[0], p[1] + d[1])

        # Keep only the points where the direction changes
        n = len(pts)
        contours.append(
            [pts[i] for i in range(n) if _cross(pts[i - 1], pts[i], pts[(i + 1) % n])]
        )

    return contours


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])


def _sign(v):
    return (v > 0) - (v < 0)


def draw(pen, contours, unit, x_offset, y_offset, convex_radius=0, concave_radius=0):
    """
    Draw traced contours with a fontTools pen, rounding corners if asked
    """

    for poly in contours:
        pts = [(x * unit + x_offset, y * unit + y_offset) for x, y in poly]
        n = len(pts)

        if not convex_radius and not concave_radius:
            pen.moveTo(pts[0])

            for p in pts[1:]:
                pen.lineTo(p)

            pen.closePath()
            continue

        segs = []

        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            # Clockwise contours make a right turn (negative cross) convex
            r = convex_radius if _cross(a, b, c) < 0 else concave_radius
            len_in = abs(b[0] - a[0]) + abs(b[1] - a[1])
            len_out = abs(c[0] - b[0]) + abs(c[1] - b[1])
            r = min(r, len_in // 2, len_out // 2)

            if r <= 0:
                segs.append((b, b, b))
                continue

            enter = (b[0] + _sign(a[0] - b[0]) * r, b[1] + _sign(a[1] - b[1]) * r)
            leave = (b[0] + _sign(c[0] - b[0]) * r, b[1] + _sign(c[1] - b[1]) * r)
            segs.append((enter, b, leave))

        pen.moveTo(segs[0][2])

        for i in range(1, n + 1):
            enter, corner, leave = segs[i % n]

            if enter == corner:
                pen.lineTo(corner)
            else:
                pen.lineTo(enter)
                pen.qCurveTo(corner, leave)

        pen.closePath()


def _notdef(rows, cols):
    """
    Hollow box, one pixel in from the cell, for missing characters
    """

    bm = [[False] * cols for _ in range(rows)]

    for r in range(1, rows - 1):
        for c in range(1, cols - 1):
            bm[r][c] = r in (1, rows - 2) or c in (1, cols - 2)

    return bm


def _spacing(spec, bm):
    """
    Return (x offset, advance) in font units for one bitmap
    """

    cols = len(bm[0])
    full = (0, spec.advance_px * spec.pixel)

    if not spec.proportional:
        return full

    ink = [c for c in range(cols) if any(row[c] for row in bm)]

    if not ink:
        return (0, spec.space_px * spec.pixel)

    if ink[0] == 0 or ink[-1] == cols - 1:
        return full

    width = (ink[-1] - ink[0] + 1) * spec.pixel
    return (spec.side_bearing - ink[0] * spec.pixel, width + 2 * spec.side_bearing)


def build(spec, flavor):
    """
    Return a fontTools TTFont, flavor is 'ttf' or 'otf'
    """

    order = [".notdef"] + [glyph_name(b) for b in range(256)]

    if len(set(order)) != len(order):
        raise ValueError("duplicate glyph names")

    bitmaps = [_notdef(spec.rows, len(spec.glyphs[0][0]))] + list(spec.glyphs)
    join = not (spec.convex_radius or spec.concave_radius)
    spacing = [_spacing(spec, bm) for bm in bitmaps]
    y_offset = -(spec.rows - spec.ascent_px) * spec.pixel
    ascender = spec.ascent_px * spec.pixel
    descender = ascender - spec.upm

    def draw_glyph(pen, bm, x_offset):
        draw(
            pen,
            trace(bm, join),
            spec.pixel,
            x_offset,
            y_offset,
            spec.convex_radius,
            spec.concave_radius,
        )

    fb = FontBuilder(spec.upm, isTTF=(flavor == "ttf"))
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({cp: order[b + 1] for cp, b in build_cmap().items()})

    if flavor == "ttf":
        glyf = {}

        for name, bm, (x, _) in zip(order, bitmaps, spacing):
            pen = TTGlyphPen(None)
            draw_glyph(pen, bm, x)
            glyf[name] = pen.glyph()

        fb.setupGlyf(glyf)
        _add_pixel_hints(fb.font)
    else:
        charstrings = {}

        for name, bm, (x, w) in zip(order, bitmaps, spacing):
            pen = T2CharStringPen(w, None)
            # CFF wants outer contours counterclockwise
            draw_glyph(ReverseContourPen(pen), bm, x)
            charstrings[name] = pen.getCharString()

        fb.setupCFF(
            spec.ps_name,
            {
                "FullName": f"{spec.family} {spec.style}",
                "FamilyName": spec.family,
                "Weight": spec.style,
                "isFixedPitch": not spec.proportional,
            },
            charstrings,
            {},
        )

    metrics = {}

    for name, bm, (x, w) in zip(order, bitmaps, spacing):
        bp = BoundsPen(None)
        draw_glyph(bp, bm, x)
        metrics[name] = (w, bp.bounds[0] if bp.bounds else 0)

    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ascender, descent=descender, lineGap=0)

    names = {
        "familyName": spec.family,
        "styleName": spec.style,
        "uniqueFontIdentifier": f"{spec.ps_name};{spec.version}",
        "fullName": f"{spec.family} {spec.style}",
        "psName": spec.ps_name,
        "version": f"Version {spec.version}",
        "copyright": spec.copyright,
        "description": spec.description,
        "licenseDescription": spec.license,
        "designer": spec.designer,
    }

    fb.setupNameTable({k: v for k, v in names.items() if v})

    fb.setupOS2(
        sTypoAscender=ascender,
        sTypoDescender=descender,
        sTypoLineGap=0,
        usWinAscent=ascender,
        usWinDescent=-descender,
        sxHeight=5 * spec.upm // 8,
        sCapHeight=7 * spec.upm // 8,
        xAvgCharWidth=round(sum(w for _, w in spacing) / len(spacing)),
        fsType=0,  # Installable, no embedding limits
        achVendID="TMPL",
        fsSelection=0x40 | 0x80,  # REGULAR, USE_TYPO_METRICS
        version=4,
        ulCodePageRange1=(1 << 0) | (1 << 30) | (1 << 31),  # Latin 1, OEM, Symbol
        ulCodePageRange2=(1 << 16),  # IBM code page 437 (OEM US)
    )

    fb.setupPost(
        isFixedPitch=0 if spec.proportional else 1,
        underlinePosition=-spec.pixel // 2,
        underlineThickness=spec.pixel,
    )

    # A fixed date keeps rebuilds byte-identical
    stamp = timestampFromString("Thu Dec 24 00:00:00 2026")
    fb.setupHead(fontRevision=float(spec.version), created=stamp, modified=stamp)
    fb.font["head"].unitsPerEm = spec.upm
    fb.font["head"].macStyle = 0
    os2 = fb.font["OS/2"]
    os2.panose.bFamilyType = 2  # Latin text
    os2.panose.bProportion = 3 if spec.proportional else 9  # Modern or monospaced
    os2.recalcUnicodeRanges(fb.font)

    return fb.font


def _add_pixel_hints(font):
    """
    Give the TrueType font a tiny control program and a gasp table.

    The outlines already sit on the pixel grid, so they need no real hints. Without any
    bytecode, though, FreeType treats the font as unhinted and runs its autohinter,
    which moved the accents on letters like â and Ä up by a pixel. A control program
    that only turns on dropout control, plus a nonzero maxSizeOfInstructions in maxp,
    makes FreeType use the TrueType engine instead, which leaves grid-aligned outlines
    exactly where they are.
    """
    prep = newTable("prep")
    prep.program = ttProgram.Program()
    prep.program.fromAssembly(
        ["PUSHW[ ]", "511", "SCANCTRL[ ]", "PUSHB[ ]", "4", "SCANTYPE[ ]"]
    )
    font["prep"] = prep

    # FreeType runs its autohinter on any TrueType font whose maxp says the largest
    # glyph program is 0 bytes, so it gets the control program's size
    maxp = font["maxp"]
    maxp.maxSizeOfInstructions = len(prep.program.getBytecode())
    maxp.maxStackElements = max(maxp.maxStackElements, 2)
    gasp = newTable("gasp")
    gasp.version = 1
    gasp.gaspRange = {0xFFFF: 0x000F}  # Grid-fit and smooth at every size
    font["gasp"] = gasp


def save_all(spec, out_dir, stem):
    """
    Write stem.ttf, stem.otf, stem.woff and stem.woff2 into out_dir
    """

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}

    for flavor in ("ttf", "otf"):
        paths[flavor] = out_dir / f"{stem}.{flavor}"
        build(spec, flavor).save(paths[flavor])

    for web in ("woff", "woff2"):
        f = TTFont(paths["ttf"], recalcTimestamp=False)
        f.flavor = web
        paths[web] = out_dir / f"{stem}.{web}"
        f.save(paths[web])

    return paths


def _row_byte(row):
    """
    One bitmap row as a byte, most significant bit first as BDF and PSF2 store it
    """

    return sum(0x80 >> x for x, on in enumerate(row) if on)


def write_bdf(path, glyphs, family, ascent_px, version, copyright_text):
    """
    Write the bitmaps as BDF, for X11 and bitmap-font tools
    """

    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    descent = rows - ascent_px
    # One BDF glyph per code point, since BDF has no shared glyphs
    entries = sorted(build_cmap().items())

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
            f"STARTCHAR {glyph_name(b)}_U{cp:04X}",
            f"ENCODING {cp}",
            f"SWIDTH {1000 * cols // rows} 0",
            f"DWIDTH {cols} 0",
            f"BBX {cols} {rows} 0 {-descent}",
            "BITMAP",
        ]
        lines += [f"{_row_byte(row):02X}" for row in glyphs[b]]
        lines.append("ENDCHAR")

    lines.append("ENDFONT")
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def write_psf2(path, glyphs):
    """
    Write PSF2 for the Linux text console (setfont), with all 256 glyphs in TempleOS
    byte order and a Unicode table
    """

    rows, cols = len(glyphs[0]), len(glyphs[0][0])
    header = struct.pack(
        "<IIIIIIII",
        PSF2_MAGIC,
        0,
        32,
        PSF2_HAS_UNICODE_TABLE,
        256,
        rows * ((cols + 7) // 8),
        rows,
        cols,
    )
    data = bytes(_row_byte(row) for g in glyphs for row in g)
    table = bytearray()

    for b in range(256):
        for cp in unicode_for_byte(b) + [PUA_BASE + b]:
            table += chr(cp).encode("utf-8")

        table.append(0xFF)  # End of this glyph's list

    path.write_bytes(header + data + bytes(table))
