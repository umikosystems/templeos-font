"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Build TTF, OTF, WOFF and WOFF2 files from pixel glyphs with fontTools.
"""

from dataclasses import dataclass, field

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.misc.timeTools import timestampFromString
from fontTools.ttLib import TTFont

from . import charmap
from .outline import OutlineStyle, draw, trace


@dataclass
class FontSpec:
    family: str
    style: str  # Subfamily, e.g. "Regular"
    version: str
    glyphs: list  # 256 bitmaps (rows top first), all the same size
    pixel: int  # Font units per bitmap pixel
    ascent_px: int  # Bitmap rows above the baseline
    advance_px: int  # Advance width in bitmap pixels
    convex_radius: int = 0
    concave_radius: int = 0
    # Proportional spacing: each glyph gets its ink width plus side_bearing on
    # both sides. Glyphs whose ink reaches the left or right edge of the cell
    # (box drawing, blocks, wide letters) keep the full cell so lines still
    # join up.
    proportional: bool = False
    side_bearing: int = 0  # Font units
    space_px: int = 0  # Advance of blank glyphs, in bitmap pixels
    copyright: str = ""
    description: str = ""
    license: str = ""
    designer: str = ""
    url: str = ""
    extra_names: dict = field(default_factory=dict)

    @property
    def rows(self):
        return len(self.glyphs[0])

    @property
    def upm(self):
        return self.pixel * self.rows

    @property
    def ps_name(self):
        return f"{self.family}-{self.style}".replace(" ", "")


def _notdef(rows, cols):
    """Hollow box, one pixel in from the cell, for missing characters."""
    bm = [[False] * cols for _ in range(rows)]
    top, bottom = 1, rows - 2
    left, right = 1, cols - 2
    for r in range(top, bottom + 1):
        for c in range(left, right + 1):
            if r in (top, bottom) or c in (left, right):
                bm[r][c] = True
    return bm


def _outline_style(spec, x_offset=0):
    return OutlineStyle(
        unit=spec.pixel,
        y_offset=-(spec.rows - spec.ascent_px) * spec.pixel,
        x_offset=x_offset,
        convex_radius=spec.convex_radius,
        concave_radius=spec.concave_radius,
    )


def _spacing(spec, bm):
    """Return (x offset, advance) in font units for one bitmap."""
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


def glyph_order():
    return [".notdef"] + [charmap.glyph_name(b) for b in range(256)]


def build(spec, flavor):
    """Return a fontTools TTFont. flavor is 'ttf' or 'otf'."""
    order = glyph_order()
    if len(set(order)) != len(order):
        raise ValueError("duplicate glyph names")
    bitmaps = [_notdef(spec.rows, len(spec.glyphs[0][0]))] + list(spec.glyphs)
    join = not (spec.convex_radius or spec.concave_radius)
    spacing = [_spacing(spec, bm) for bm in bitmaps]
    styles = [_outline_style(spec, off) for off, _ in spacing]
    ascender = spec.ascent_px * spec.pixel
    descender = ascender - spec.upm

    fb = FontBuilder(spec.upm, isTTF=(flavor == "ttf"))
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({cp: order[b + 1] for cp, b in charmap.build_cmap().items()})

    if flavor == "ttf":
        glyf = {}
        for name, bm, style in zip(order, bitmaps, styles):
            pen = TTGlyphPen(None)
            draw(pen, trace(bm, join), style)
            glyf[name] = pen.glyph()
        fb.setupGlyf(glyf)
        _add_pixel_hints(fb.font)
    else:
        charstrings = {}
        for name, bm, style, (_, w) in zip(order, bitmaps, styles, spacing):
            pen = T2CharStringPen(w, None)
            # CFF wants outer contours counterclockwise
            draw(ReverseContourPen(pen), trace(bm, join), style)
            charstrings[name] = pen.getCharString()
        fb.setupCFF(
            spec.ps_name,
            {"FullName": f"{spec.family} {spec.style}", "FamilyName": spec.family,
             "Weight": spec.style, "isFixedPitch": not spec.proportional},
            charstrings,
            {},
        )

    metrics = {}
    for name, bm, style, (_, w) in zip(order, bitmaps, styles, spacing):
        bp = BoundsPen(None)
        draw(bp, trace(bm, join), style)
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
        "vendorURL": spec.url,
    }
    names.update(spec.extra_names)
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
    fb.setupPost(isFixedPitch=0 if spec.proportional else 1, underlinePosition=-spec.pixel // 2,
                 underlineThickness=spec.pixel)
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
    """Give the TrueType font a tiny control program and a gasp table.

    The outlines already sit on the pixel grid, so they need no real hints.
    Without any bytecode, though, FreeType treats the font as unhinted and
    runs its autohinter, which moved the accents on letters like â and Ä up
    by a pixel. A control program that only turns on dropout control, plus a
    nonzero maxSizeOfInstructions in maxp, makes FreeType use the TrueType
    engine instead, which leaves grid-aligned outlines exactly where they
    are.
    """
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import ttProgram

    prep = newTable("prep")
    prep.program = ttProgram.Program()
    prep.program.fromAssembly(["PUSHW[ ]", "511", "SCANCTRL[ ]",
                               "PUSHB[ ]", "4", "SCANTYPE[ ]"])
    font["prep"] = prep
    # FreeType runs its autohinter on any TrueType font whose maxp says the
    # largest glyph program is 0 bytes, so give it the control program's size.
    maxp = font["maxp"]
    maxp.maxSizeOfInstructions = len(prep.program.getBytecode())
    maxp.maxStackElements = max(maxp.maxStackElements, 2)
    gasp = newTable("gasp")
    gasp.version = 1
    gasp.gaspRange = {0xFFFF: 0x000F}  # Grid-fit and smooth at every size
    font["gasp"] = gasp


def save_all(spec, out_dir, stem):
    """Write stem.ttf, stem.otf, stem.woff and stem.woff2 into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for flavor in ("ttf", "otf"):
        font = build(spec, flavor)
        p = out_dir / f"{stem}.{flavor}"
        font.save(p)
        paths[flavor] = p
    for web in ("woff", "woff2"):
        f = TTFont(paths["ttf"], recalcTimestamp=False)
        f.flavor = web
        p = out_dir / f"{stem}.{web}"
        f.save(p)
        paths[web] = p
    return paths
