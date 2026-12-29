"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Preview sheets for the generated fonts.
"""

from PIL import Image, ImageChops, ImageDraw, ImageFont

from . import charmap


def _text(img, xy, s, font, fill, u):
    """Draw text and keep pixels hard (no antialiasing) for the exact font."""
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).text(xy, s, font=font, fill=255)
    mask = mask.point(lambda v: 255 if v >= 128 else 0)
    layer = Image.new("RGBA", img.size, fill + (255,))
    layer.putalpha(mask)
    img.alpha_composite(layer)


def _window(img, box, title, colors, font, u):
    """TempleOS-style window: white body, double blue border, title in the border."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    blue = colors["BLUE"] + (255,)
    d.rectangle(box, fill=colors["WHITE"] + (255,))
    d.rectangle((x0, y0, x1, y1), outline=blue, width=u)
    d.rectangle((x0 + 2 * u, y0 + 2 * u, x1 - 2 * u, y1 - 2 * u), outline=blue, width=u)
    tw = int(font.getlength(title))
    tx = (x0 + x1 - tw) // 2
    d.rectangle((tx - u * 8, y0, tx + tw + u * 8, y0 + 8 * u), fill=blue)
    _text(img, (tx, y0), title, font, colors["WHITE"], u)


def charset_sheet(path, ttf_path, colors, scale=4):
    """All 256 glyphs drawn through the TTF, 16 per row, with hex labels."""
    u = scale
    cell = 8 * u
    font = ImageFont.truetype(str(ttf_path), cell)
    small = ImageFont.truetype(str(ttf_path), 16)
    gap = 3 * u
    label_w = 3 * 16 + 2 * u
    W = 2 * 10 * u + label_w + 16 * (cell + gap)
    H = 2 * 10 * u + 20 + 16 * (cell + gap) + 8 * u
    img = Image.new("RGBA", (W, H), colors["WHITE"] + (255,))
    _window(img, (0, 0, W - 1, H - 1), "TempleOS sys_font_std, all 256 glyphs", colors, small, 2)
    ox, oy = 10 * u + label_w, 10 * u + 22
    for c in range(16):
        _text(img, (ox + c * (cell + gap) + cell // 2 - 8, oy - 18), f"{c:X}", small, colors["DKGRAY"], 2)
    for b in range(256):
        r, c = divmod(b, 16)
        x, y = ox + c * (cell + gap), oy + r * (cell + gap)
        if c == 0:
            _text(img, (10 * u, y + cell // 2 - 8), f"{r:X}_", small, colors["DKGRAY"], 2)
        ImageDraw.Draw(img).rectangle((x - 1, y - 1, x + cell, y + cell),
                                      fill=colors["LTGRAY"] + (50,))
        _text(img, (x, y), chr(charmap.PUA_BASE + b), font, colors["BLUE"], u)
    img.save(path)


def proof_sheet(path, glyphs, ttf_path, colors, sample="Holy C! TempleOS 8x8"):
    """Left: pixels straight from FontStd.HC. Middle: the TTF through FreeType.
    Right: the difference, which is empty when they match."""
    u = 6
    font = ImageFont.truetype(str(ttf_path), 8 * u)
    n = len(sample)
    w, h = n * 8 * u, 8 * u
    src = Image.new("L", (w, h), 0)
    for i, ch in enumerate(sample):
        b = ch.encode("cp437")[0]
        for r in range(8):
            for c in range(8):
                if glyphs[b][r][c]:
                    src.paste(255, (i * 8 * u + c * u, r * u, i * 8 * u + (c + 1) * u, (r + 1) * u))
    ttf = Image.new("L", (w, h), 0)
    ImageDraw.Draw(ttf).text((0, 7 * u), sample, font=font, fill=255, anchor="ls")
    diff = ImageChops.difference(src, ttf)
    pad = 4 * u
    small = ImageFont.truetype(str(ttf_path), 16)
    img = Image.new("RGBA", (w + 2 * pad, 3 * (h + pad + 24) + pad + 24), colors["WHITE"] + (255,))
    _window(img, (0, 0, img.width - 1, img.height - 1), "Source pixels vs font file", colors, small, 2)
    y = pad + 10
    for label, layer, color in (("FontStd.HC bitmap", src, "BLUE"),
                                ("TempleOS-Regular.ttf via FreeType", ttf, "PURPLE"),
                                ("Difference (blank = identical)", diff, "LTRED")):
        _text(img, (pad, y), label, small, colors["DKGRAY"], 2)
        y += 22
        lay = Image.new("RGBA", layer.size, colors[color] + (255,))
        lay.putalpha(layer)
        ImageDraw.Draw(img).rectangle((pad - 2, y - 2, pad + w + 1, y + h + 1),
                                      outline=colors["LTGRAY"] + (255,))
        img.alpha_composite(lay, (pad, y))
        y += h + pad
    img.save(path)
    return diff.getbbox() is None


def sample_sheet(path, ttf_path, colors, lines, scale=2):
    """A TempleOS-like window of text at one scale."""
    u = scale
    font = ImageFont.truetype(str(ttf_path), 8 * u)
    cols = max(len(s) for s in lines) + 4
    W, H = cols * 8 * u, (len(lines) + 4) * 8 * u
    img = Image.new("RGBA", (W, H), colors["WHITE"] + (255,))
    _window(img, (0, 0, W - 1, H - 1), "Adam", colors, font, u)
    for i, s in enumerate(lines):
        color = colors["BLUE"] if i else colors["PURPLE"]
        if s.startswith("//"):
            color = colors["GREEN"]
        _text(img, (2 * 8 * u, (2 + i) * 8 * u), s, font, color, u)
    img.save(path)


def halo_specimen(path, halo_ttf, colors, lines):
    img = Image.new("RGBA", (1800, 140 * len(lines) + 120), colors["WHITE"] + (255,))
    small = ImageFont.truetype(str(halo_ttf), 24)
    d = ImageDraw.Draw(img)
    d.text((40, 30), "TempleOS Halo", font=small, fill=colors["DKGRAY"])
    cycle = ["LTBLUE", "PURPLE", "BLUE", "LTPURPLE"]
    for i, s in enumerate(lines):
        f = ImageFont.truetype(str(halo_ttf), 96)
        d.text((40, 90 + i * 140), s, font=f, fill=colors[cycle[i % len(cycle)]])
    img.save(path)
