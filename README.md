# TempleOS Font Generator

This project reads TempleOS's own system font out of its HolyC source and turns it into font files you can install on a normal computer. It also makes **TempleOS Halo**, a softer display version of the same letters, and draws title art in the TempleOS logo's colors with the logo's own sword, a halo and sparkles.

Nothing is traced or redrawn by hand. Every pixel comes from the 256 numbers in `Kernel/FontStd.HC`, and the build checks every font file against them pixel by pixel.

## Using the fonts

The exact font is drawn on an 8 pixel grid, so it looks sharpest at 8, 16, 24 or 32 pixels (any multiple of 8). At other sizes it still works but pixels become uneven.

- At 96 DPI (Windows default), 16 px is 12 pt and 24 px is 18 pt.
- On macOS, 1 pt is 1 px at 1x, so pick 8, 16 or 24 pt.
- Turn off "bold" and "italic" in apps that offer them; the font only has its regular style, like TempleOS.

### Typing the special TempleOS characters

TempleOS text is bytes, not Unicode, so the fonts map it like this:

- `0x20-0x7E`: normal ASCII.
- `0x80-0xFE`: code page 437 (the old IBM PC set): accented letters, box drawing, shading blocks, Greek letters and so on, at their normal Unicode places (Ç is U+00C7, ░ is U+2591).
- **Every** byte `0x00-0xFF` is also at **U+F000 + byte** in the Private Use Area. TempleOS's own box-drawing set (`0x02-0x0D`), the shifted-space dot (`0x1F`) and the solid blocks at `0x7F` and `0xFF` are only there, because the same shapes already have Unicode places in the code page 437 range. For example, byte `0x7F` is U+F07F.

### Making your own title art

The fonts have to be built once first. Then:

```sh
python3 build.py --title-only --title "HolyPSP" --tagline "PSP games on TempleOS" --command "C:/Home>HolyPSP;"
```

## How the title art is styled

The default `logo` theme follows the original TempleOS logo (`source/TempleOS-logo.png`):

- **Letters:** TempleOS Halo in solid yellow with a black outline and a dark gray shadow down and to the right, the same colors as the logo's "TempleOS". Around them sits a thick white sticker outline with a TempleOS blue shadow under it, and each letter is nudged up or down and tilted a little, for the anime touch from the example art.
- **Sword:** the sword from the logo, taken pixel for pixel by `templeosfont/logosword.py`: the white and light gray dithered blade, the gold crossguard and the faded grip. In the logo, 540 of its pixels are hidden behind the scales and the letters. Those are filled with the logo's own blade pixels from further along the blade, which is the same all the way down, so there's no visible seam. It's scaled by a whole number so its pixels stay square, and it lies at the logo's angle, crossing the middle of the title the way it crosses "TempleOS" in the logo.
- **Halo:** a gold pixel ring floating above the title.
- **Sparkles:** white and yellow twinkles, a red heart and a small yellow cross.
- **Tagline:** the exact TempleOS font in TempleOS blue, with a thin white edge so it stays readable where it crosses the sword.
- **Background:** the logo's light cyan with soft white light in two corners, thin white rings, a faint grid of TempleOS character cells and the double blue border TempleOS draws around windows.

The `pastel` theme is the first version: white background, a cyan to blue to purple fill, a light purple shadow and a pixel sword drawn new in TempleOS colors.

Every color is one of the 16 TempleOS colors, except the soft glows behind the halo and sword and the corner light, which blend for the anime look. `--no-glow` removes the glows. Blends inside letters are made the way TempleOS makes in-between shades, by dithering two palette colors (its `ROPF_DITHER` flag).

## How the exact font is made

1. `templeosfont/hcparse.py` finds `U64 sys_font_std[256]= {` in `FontStd.HC` and reads the 256 hex numbers. Each number is one character: the lowest byte is the top row, and inside a byte bit 0 is the leftmost pixel. That order comes from TempleOS itself (`Kernel/Display.HC` flips each row byte through `rev_bits_table` before writing to VGA memory).
2. `templeosfont/outline.py` traces each glyph's pixels into clean outlines, one square per pixel merged into shapes with no overlaps.
3. `templeosfont/fontbuild.py` builds the fonts with fontTools: 1 pixel is 128 font units, the em is 8 pixels, 7 rows sit above the baseline and 1 below, and every character is 8 pixels wide.
4. `templeosfont/bitmapfonts.py` writes the BDF and PSF bitmap files straight from the same pixels.
5. `templeosfont/verify.py` checks everything (below).

TempleOS Halo uses the same pixels with every outer corner rounded, small inner fillets, and proportional spacing (each letter's ink width plus half a pixel each side). Box drawing and block characters keep the full 8 pixel width so lines still join.

## The checks

Each build runs these over all 256 glyphs and stops with an error if any fails:

1. The parsed pixels turn back into exactly the same 64-bit numbers as `FontStd.HC`.
2. In the TTF, OTF, WOFF and WOFF2 files, every pixel of every glyph is tested at its center and near its four corners against the outline, so a shape that is slightly too big or small also fails. Widths and the character map are checked too.
3. FreeType (through Pillow) draws every character from the TTF and the OTF at 8, 16, 24 and 32 px, with and without smoothing, and the result has to equal the source pixels exactly, with no grey pixels.
4. The BDF and PSF files are read back and compared.

One thing the checks caught: FreeType 2.14 moved a whole row of some accented letters (â, ê, î, Ä, Ö) up by a pixel. Two fixes are in the build: the TrueType font carries a tiny control program so FreeType doesn't run its autohinter, and pixels that touch only at a corner are traced as one shape.

## Licence

- **The glyph data** is from TempleOS by Terry A. Davis. TempleOS is public domain, and `Doc/Credits.DD` says `FontStd.HC` was taken from FreeDOS and is public domain.
- **The palette** (`GrPalette.HC`) is from TempleOS, public domain.
- **The logo** (`TempleOS-logo.png`), which the sword comes from, is TempleOS's own logo and public domain like the rest of TempleOS.
- **This project and the fonts it makes** are dedicated to the public domain under the Unlicense (see `LICENSE`).
- TempleOS's Cyrillic font is not used; its credits say it was taken without permission.
- github.com/rendello/templeos_font was not used or copied. This project was written separately.
