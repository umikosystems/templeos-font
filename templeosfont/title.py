"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Title art: big lettering in the TempleOS Halo font with the sword from the
original TempleOS logo behind it, a halo above, sparkles around it and an
optional tagline and command line in the exact TempleOS font.

Two color themes:

* "logo" (default) follows the TempleOS logo: light cyan background, yellow
  letters with a black outline and a dark gray shadow down and to the right,
  and the logo's own sword. A white sticker outline and small tilts add the
  anime touch.
* "pastel" is the first version, after the example art: white background,
  a cyan to blue to purple fill, a white sticker outline and a light purple
  shadow, with a pixel sword drawn new in TempleOS colors.

Every color is one of TempleOS's 16. Blends are made the way TempleOS makes
in-between shades (it has a ROPF_DITHER flag for this): an ordered dither
between two palette colors. The soft glows behind the halo and sword and the
corner light are the only non-palette touches; glow=False turns the glows
off.
"""

import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from . import logosword, sprites

BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0

THEMES = {
    "logo": dict(
        background="LTCYAN", corner_lights=["WHITE", "WHITE"], rings="WHITE", grid="BLUE",
        fill=["YELLOW"], fill_angle=90, inner_outline="BLACK", letter_shadow="DKGRAY",
        sticker="WHITE", sticker_shadow="BLUE", tagline=["BLUE"], sword="logo",
        sparkles=["WHITE", "YELLOW", "WHITE", "LTRED", "WHITE", "YELLOW", "YELLOW", "WHITE"],
        sword_glow="WHITE",
    ),
    "pastel": dict(
        background="WHITE", corner_lights=["LTPURPLE", "LTCYAN"], rings="LTGRAY", grid="LTBLUE",
        fill=["LTCYAN", "LTBLUE", "LTPURPLE"], fill_angle=-12, inner_outline=None,
        letter_shadow=None, sticker="WHITE", sticker_shadow="LTPURPLE",
        tagline=["BLUE", "PURPLE"], sword="drawn",
        sparkles=["LTPURPLE", "LTCYAN", "LTBLUE", "LTRED", "LTBLUE", "LTPURPLE", "YELLOW", "LTPURPLE"],
        sword_glow="LTCYAN",
    ),
}


@dataclass
class TitleSpec:
    text: str = "TempleOS"
    tagline: str = "God's official temple"
    command: str = ""  # Shown in a pill under the tagline, e.g. "C:/Home>Dir;"
    width: int = 2560
    height: int = 1440
    theme: str = "logo"
    gradient: list = field(default_factory=list)  # Overrides the theme's fill colors
    transparent: bool = False
    sword: bool = True
    halo: bool = True
    sparkles: bool = True
    glow: bool = True
    bounce: bool = True
    frame: bool = True  # TempleOS-style double blue border around the art
    logo_path: str = ""  # TempleOS logo PNG, for the logo sword


def dither_fill(size, stops, colors, cell, origin=(0, 0), angle=-12, band=0.3):
    """Ordered-dither gradient across stops, as an RGB image.

    The gradient runs along angle degrees (0 is left to right, 90 is top to
    bottom). Each dither cell is cell x cell pixels, so the pattern reads as
    TempleOS pixels. band is the share of each step that is dithered; the
    rest is solid color, which keeps letters clean and the blend short.
    """
    w, h = size
    if len(stops) == 1:
        return Image.new("RGB", size, colors[stops[0]])
    ys, xs = np.mgrid[0:h, 0:w]
    a = math.radians(angle)
    t = xs * math.cos(a) + ys * math.sin(a)
    t = (t - t.min()) / max(1e-6, t.max() - t.min())
    seg = np.minimum((t * (len(stops) - 1)).astype(int), len(stops) - 2)
    frac = t * (len(stops) - 1) - seg
    frac = np.clip((frac - 0.5) / max(band, 1e-6) + 0.5, 0.0, 1.0)
    cx = ((xs + origin[0]) // cell) % 4
    cy = ((ys + origin[1]) // cell) % 4
    idx = seg + (frac > BAYER4[cy, cx])
    lut = np.array([colors[s] for s in stops], dtype=np.uint8)
    return Image.fromarray(lut[idx], "RGB")


def _paste_color(canvas, mask, color, offset=(0, 0)):
    layer = Image.new("RGBA", mask.size, color + (255,))
    layer.putalpha(mask)
    canvas.alpha_composite(layer, offset)


def _shift(mask, dx, dy):
    out = Image.new("L", mask.size, 0)
    out.paste(mask, (dx, dy))
    return out


def _fill_holes(mask):
    """Make every pixel the outside can't reach solid, keeping soft outer edges.

    The flood starts at a corner and spreads through everything that is not
    fully opaque, so the soft edge pixels outside keep their values and any
    gap or faint spot enclosed by the sticker becomes solid.
    """
    walls = mask.point(lambda v: 255 if v >= 250 else 0)
    ImageDraw.floodfill(walls, (0, 0), 128)
    enclosed = walls.point(lambda v: 0 if v == 128 else 255)
    return ImageChops.lighter(mask, enclosed)


def _bounce_pattern(n):
    """Small up/down offsets and tilts per letter, like hand-placed stickers."""
    ys = [0.0, -0.45, 0.25, -0.2, 0.4, -0.35, 0.15, -0.5, 0.3, -0.1]
    rot = [-4.0, 3.0, -2.0, 5.0, -3.5, 2.5, -5.0, 3.5, -1.5, 4.0]
    return [(ys[i % len(ys)], rot[i % len(rot)]) for i in range(n)]


def _word(spec, theme, font, unit, colors):
    """Render the title word with all its outline and shadow layers."""
    inner = max(2, round(unit * 0.28)) if theme["inner_outline"] else 0
    sticker = max(2, round(unit * 0.85))
    lshadow = max(2, round(unit * 0.32)) if theme["letter_shadow"] else 0
    sdrop = round(unit * 0.75)
    stroke = inner + lshadow + sticker  # Room for every layer
    pad = stroke * 2 + unit * 2
    advances = [font.getlength(ch) for ch in spec.text]
    tighten = unit * 0.15 - inner
    ascent, descent = font.getmetrics()
    word_w = int(sum(advances) - tighten * max(0, len(spec.text) - 1)) + 2 * pad
    word_h = ascent + descent + 2 * pad + sdrop
    masks = {k: Image.new("L", (word_w, word_h), 0) for k in ("fill", "inner", "sticker")}
    bounce = _bounce_pattern(len(spec.text)) if spec.bounce else [(0, 0)] * len(spec.text)
    x = pad
    for ch, adv, (dy, rot) in zip(spec.text, advances, bounce):
        if ch.strip():
            lw, lh = int(adv + 2 * pad), ascent + descent + 2 * pad
            for key, width in (("fill", 0), ("inner", inner), ("sticker", inner + lshadow + sticker)):
                m = Image.new("L", (lw, lh), 0)
                ImageDraw.Draw(m).text((pad, pad), ch, font=font, fill=255,
                                       stroke_width=width, stroke_fill=255)
                if rot:
                    m = m.rotate(rot, resample=Image.BICUBIC, center=(lw / 2, lh / 2))
                ox, oy = int(x - pad), int(dy * unit)
                region = masks[key].crop((ox, oy, ox + lw, oy + lh))
                masks[key].paste(ImageChops.lighter(region, m), (ox, oy))
        x += adv - tighten
    # Close tiny gaps and fill counters so the sticker reads as one piece
    masks["sticker"] = _fill_holes(masks["sticker"].filter(ImageFilter.MaxFilter(3)))

    word = Image.new("RGBA", (word_w, word_h), (0, 0, 0, 0))
    if theme["sticker_shadow"]:
        _paste_color(word, _shift(masks["sticker"], 0, sdrop), colors[theme["sticker_shadow"]])
    _paste_color(word, masks["sticker"], colors[theme["sticker"]])
    outline = masks["inner"] if inner else masks["fill"]
    if lshadow:
        # The logo's dark gray shadow: the outlined letters moved down and right
        _paste_color(word, _shift(outline, lshadow, lshadow), colors[theme["letter_shadow"]])
    if inner:
        _paste_color(word, outline, colors[theme["inner_outline"]])
    fill = masks["fill"]
    bbox = fill.getbbox() or (0, 0, word_w, word_h)
    grad = dither_fill((bbox[2] - bbox[0], bbox[3] - bbox[1]), spec.gradient or theme["fill"],
                       colors, cell=max(1, unit // 3), angle=theme["fill_angle"])
    glayer = grad.convert("RGBA")
    glayer.putalpha(fill.crop(bbox))
    word.alpha_composite(glayer, (bbox[0], bbox[1]))
    return word.crop(word.getbbox())


def render(spec, halo_font_path, exact_font_path, colors, unit=None):
    theme = THEMES[spec.theme]
    W, H = spec.width, spec.height
    if unit is None:
        # Font pixel size in output pixels: fit the title into ~70% of the width
        probe = ImageFont.truetype(str(halo_font_path), 800)
        text_w_em = probe.getlength(spec.text) / 800  # In ems (1 em = 8 font pixels)
        unit = max(4, int(W * 0.70 / (text_w_em * 8)))
        unit = min(unit, int(H * 0.28 / 8))
    font = ImageFont.truetype(str(halo_font_path), unit * 8)
    word = _word(spec, theme, font, unit, colors)

    # Vertical layout: halo, (drawn sword's hilt), word, tagline, command
    tag_unit = max(2, round(unit * 0.34))
    exact = ImageFont.truetype(str(exact_font_path), tag_unit * 8)
    tag_h = tag_unit * 8 if spec.tagline else 0
    cmd_h = tag_unit * 14 if spec.command else 0
    sp = max(1, round(unit * 0.55))  # Sprite pixel size
    drawn = spec.sword and theme["sword"] == "drawn"
    halo_h = 16 * sp if spec.halo else 0
    hilt_h = (sprites.POMMEL_ROWS + sprites.GRIP_ROWS + sprites.GUARD_ROWS) * sp
    top_space = (hilt_h + 4 * sp if drawn else 0) + halo_h
    overhang = 6 * sp if drawn else 0  # Blade tip below the word
    block_h = (top_space + word.height + overhang + (tag_h + unit * 2 if tag_h else 0)
               + (cmd_h + unit if cmd_h else 0))
    if block_h > H * 0.86 and unit > 4:
        # Too tall (short titles get big letters): shrink and lay out again
        smaller = max(4, min(unit - 1, int(unit * H * 0.84 / block_h)))
        return render(spec, halo_font_path, exact_font_path, colors, unit=smaller)
    top = (H - block_h) // 2
    word_x = (W - word.width) // 2
    word_y = top + top_space
    if spec.sword and theme["sword"] == "logo":
        # Put the word where the whole logo sword fits on the canvas behind it
        grid, origin = _logo_sword_grid(spec.logo_path, colors)
        scale = _logo_sword_scale(grid, H)
        ly = LOGO_WORD_CENTER[1] - origin[1]
        lo, hi = ly * scale, H - (len(grid) - ly) * scale
        cy = min(max(word_y + word.height // 2, lo), hi) if lo <= hi else (lo + hi) // 2
        word_y = cy - word.height // 2
    cx = W // 2
    below_y = word_y + word.height

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not spec.transparent:
        _background(canvas, colors, unit, theme)

    if spec.sword and theme["sword"] == "logo":
        _logo_sword(canvas, spec, theme, colors, unit, H, (word_x, word_y, word.width, word.height))
    elif drawn:
        blade_len = int(word.height / sp)
        sw = sprites.to_image(sprites.sword(blade_len), sp, colors)
        sx = cx - sw.width // 2
        sy = word_y - 2 * sp - (1 + sprites.POMMEL_ROWS + sprites.GRIP_ROWS) * sp
        below_y = max(below_y, sy + sw.height)
        if spec.glow:
            _glow(canvas, sw, (sx, sy), colors[theme["sword_glow"]], radius=unit * 1.2, strength=0.55)
        if spec.halo:
            _draw_halo(canvas, spec, colors, sp, unit, cx, sy - 3 * sp)
        canvas.alpha_composite(sw, (sx, sy))

    if spec.halo and not drawn:
        _draw_halo(canvas, spec, colors, sp, unit, cx, word_y - 2 * sp)

    canvas.alpha_composite(word, (word_x, word_y))

    if spec.sparkles:
        _sparkles(canvas, colors, theme, sp, (word_x, word_y, word_x + word.width, word_y + word.height))

    y = max(word_y + word.height + unit * 2, below_y + unit)
    if spec.tagline:
        _exact_text(canvas, spec.tagline, exact, tag_unit, cx, y, theme["tagline"], colors)
        y += tag_h + unit * 2
    if spec.command:
        _command_pill(canvas, spec.command, exact, tag_unit, cx, y, colors)

    if spec.frame and not spec.transparent:
        _frame(canvas, colors, max(2, unit // 6))
    return canvas


def _logo_sword(canvas, spec, theme, colors, unit, H, word_box):
    """Draw the TempleOS logo's sword diagonally behind the word, as in the logo.

    The sword is scaled by a whole number so its pixels stay square, and
    placed so its blade crosses the middle of the word the way it crosses
    "TempleOS" in the logo.
    """
    grid, origin = _logo_sword_grid(spec.logo_path, colors)
    scale = _logo_sword_scale(grid, H)
    img = sprites.to_image(grid, scale, colors)
    lx, ly = LOGO_WORD_CENTER[0] - origin[0], LOGO_WORD_CENTER[1] - origin[1]
    wx, wy, ww, wh = word_box
    sx = int(wx + ww / 2 - lx * scale)
    sy = int(wy + wh / 2 - ly * scale)
    if spec.glow:
        _glow(canvas, img, (sx, sy), colors[theme["sword_glow"]], radius=unit * 1.0, strength=0.6)
    canvas.alpha_composite(img, (sx, sy))


_SWORD_CACHE = {}
LOGO_WORD_CENTER = (171, 125)  # Middle of "TempleOS" in the 350x290 logo


def _logo_sword_scale(grid, H):
    """Largest whole-number scale that keeps the sword within the canvas height."""
    return max(1, int(H * 0.98 / len(grid)))


def _logo_sword_grid(path, colors):
    if path not in _SWORD_CACHE:
        _SWORD_CACHE[path] = logosword.extract(path, colors, with_origin=True)
    return _SWORD_CACHE[path]


def _draw_halo(canvas, spec, colors, sp, unit, cx, bottom):
    """Halo floating with its lower edge at y=bottom, centered on cx."""
    hp = max(1, round(sp * 0.8))
    hl = sprites.to_image(sprites.halo(), hp, colors)
    hx, hy = cx - hl.width // 2, bottom - hl.height
    if spec.glow:
        _glow(canvas, hl, (hx, hy), colors["YELLOW"], radius=unit * 1.6, strength=0.9)
    canvas.alpha_composite(hl, (hx, hy))


def _glow(canvas, sprite, pos, color, radius, strength):
    a = sprite.split()[3]
    pad = int(radius * 3)
    big = Image.new("L", (sprite.width + 2 * pad, sprite.height + 2 * pad), 0)
    big.paste(a, (pad, pad))
    big = big.filter(ImageFilter.GaussianBlur(radius))
    big = big.point(lambda v: min(255, int(v * strength)))
    layer = Image.new("RGBA", big.size, color + (255,))
    layer.putalpha(big)
    canvas.alpha_composite(layer, (pos[0] - pad, pos[1] - pad))


def _exact_text(canvas, text, font, u, cx, y, stops, colors):
    """Draw text in the exact TempleOS font, with a dithered blend if given two colors."""
    w = int(font.getlength(text))
    mask = Image.new("L", (w + 4 * u, 10 * u), 0)
    ImageDraw.Draw(mask).text((2 * u, u), text, font=font, fill=255)
    mask = mask.point(lambda v: 255 if v >= 128 else 0)  # Keep pixels hard
    # Thin white edge so the line stays readable where it crosses the sword
    edge = mask.filter(ImageFilter.MaxFilter(2 * max(1, u // 2) + 1))
    _paste_color(canvas, edge, colors["WHITE"], (cx - mask.width // 2, y - u))
    grad = dither_fill(mask.size, stops, colors, cell=max(1, u // 2), angle=0).convert("RGBA")
    grad.putalpha(mask)
    canvas.alpha_composite(grad, (cx - mask.width // 2, y - u))


def _command_pill(canvas, text, font, u, cx, y, colors):
    w = int(font.getlength(text))
    pw, ph = w + 8 * u, 14 * u
    x0, y0 = cx - pw // 2, y
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), radius=ph // 2,
                        fill=colors["WHITE"] + (255,), outline=colors["BLUE"] + (255,),
                        width=max(2, u // 2))
    mask = Image.new("L", (w + 2 * u, 10 * u), 0)
    ImageDraw.Draw(mask).text((u, u), text, font=font, fill=255)
    mask = mask.point(lambda v: 255 if v >= 128 else 0)
    _paste_color(canvas, mask, colors["BLUE"], (cx - mask.width // 2, y0 + 2 * u))


def _sparkles(canvas, colors, theme, sp, box):
    x0, y0, x1, y1 = box
    h = y1 - y0
    c = theme["sparkles"]
    core = "YELLOW" if c[0] == "WHITE" else "WHITE"
    items = [
        (sprites.sparkle(6, c[0], core, fat=1.7), (x1 - 2 * sp, y0 - 7 * sp)),
        (sprites.sparkle(3, c[1], "WHITE"), (x1 + 6 * sp, y0 - 14 * sp)),
        (sprites.plus(2, c[2]), (x1 + 13 * sp, y0 - 6 * sp)),
        (sprites.heart(c[3]), (x1 - 13 * sp, y0 - 3 * sp)),
        (sprites.sparkle(4, c[4], core, fat=1.4), (x0 - 9 * sp, y0 + h // 3)),
        (sprites.plus(1, c[5]), (x0 - 2 * sp, y0 - 4 * sp)),
        (sprites.cross(c[6]), (x0 + 4 * sp, y1 - 1 * sp)),
        (sprites.sparkle(2, c[7], core), (x1 + 3 * sp, y1 - 2 * sp)),
    ]
    for grid, (x, y) in items:
        img = sprites.to_image(grid, sp, colors)
        canvas.alpha_composite(img, (int(x - img.width / 2), int(y - img.height / 2)))


def _background(canvas, colors, unit, theme):
    W, H = canvas.size
    canvas.paste(colors[theme["background"]] + (255,), (0, 0, W, H))
    # Soft light in two corners, like the example art
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for name, (gx, gy), r in zip(theme["corner_lights"],
                                 ((W * 0.85, H * 0.05), (W * 0.12, H * 0.95)),
                                 (W * 0.28, W * 0.24)):
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).ellipse((gx - r, gy - r, gx + r, gy + r), fill=60)
        m = m.filter(ImageFilter.GaussianBlur(r * 0.45))
        layer = Image.new("RGBA", (W, H), colors[name] + (255,))
        layer.putalpha(m)
        glow.alpha_composite(layer)
    canvas.alpha_composite(glow)
    # Thin rings, a nod to the circles in the example
    d = ImageDraw.Draw(canvas)
    ring = colors[theme["rings"]] + (90,)
    lw = max(1, unit // 10)
    for cxr, cyr, r in ((W * 0.5, H * 0.52, H * 0.62), (W * 0.5, H * 0.52, H * 0.86),
                        (W * 0.06, H * 0.32, H * 0.06), (W * 0.93, H * 0.8, H * 0.05)):
        d.ellipse((cxr - r, cyr - r, cxr + r, cyr + r), outline=ring, width=lw)
    # Faint grid of TempleOS character cells at the title's scale
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = unit * 8
    gc = colors[theme["grid"]] + (16,)
    for gx in range(0, W, step):
        gd.line((gx, 0, gx, H), fill=gc, width=1)
    for gy in range(0, H, step):
        gd.line((0, gy, W, gy), fill=gc, width=1)
    canvas.alpha_composite(grid)


def _frame(canvas, colors, t):
    """Double blue border, the way TempleOS draws window edges."""
    W, H = canvas.size
    d = ImageDraw.Draw(canvas)
    blue = colors["BLUE"] + (255,)
    m = t * 3
    d.rectangle((m, m, W - 1 - m, H - 1 - m), outline=blue, width=t)
    m2 = m + t * 2
    d.rectangle((m2, m2, W - 1 - m2, H - 1 - m2), outline=blue, width=t)
