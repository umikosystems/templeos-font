# TempleOS Font Generator

Turns TempleOS's own system font into font files you can install on any computer, straight from the 256 numbers in TempleOS's `Kernel/FontStd.HC`. Nothing is traced or redrawn by hand, and every build checks every font file against those numbers pixel by pixel.

It makes two fonts:

- **TempleOS**, the exact 8x8 font, as TTF, OTF, WOFF, WOFF2, BDF and PSF.
- **TempleOS Halo**, a softer display version of the same letters for titles.

It can also draw title art in the TempleOS logo's colors, with the logo's own sword and a halo.

## Setup

You need Python 3.10 or newer.

- **Windows:** install Python from python.org (tick "Add python.exe to PATH"), then use `py` in place of `python3` below.
- **macOS:** `brew install python`, or install it from python.org.
- **Linux:** `sudo apt install python3 python3-pip python3-venv` (Debian and Ubuntu) or your distro's Python package.

Then, in this folder:

```sh
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Build the fonts

```sh
python3 build.py
```

A progress bar shows the build and the checks. The fonts end up in `dist/fonts`. If a check fails, the build stops and lists what went wrong.

`python3 build.py --fetch` downloads `FontStd.HC` and `GrPalette.HC` from TempleOS again first and checks them against pinned hashes.

## Draw title art

```sh
python3 build.py --title "HolyPSP"
```

This writes `dist/title/holypsp.png` and `dist/title/holypsp-transparent.png`, which has no background and is cropped to the title. The fonts are built first if they aren't there yet.

| Option | What it does |
| --- | --- |
| `--title "Text"` | The title to draw |
| `--no-sword` | Leave out the sword |
| `--no-halo` | Leave out the halo |
| `--width 2560 --height 1440` | Image size in pixels |
| `--out path/name.png` | Where to save it |

## Install the fonts

- **Windows:** right-click `TempleOS-Regular.ttf` and choose Install.
- **macOS:** double-click `TempleOS-Regular.otf` and choose Install Font.
- **Linux:** copy the `.otf` files to `~/.local/share/fonts`, then run `fc-cache -f`. For the text console, run `setfont dist/fonts/TempleOS-8x8.psf`.

The exact font looks sharpest at 8, 16, 24 or 32 px. It has only a regular style, so turn off bold and italic.

TempleOS's special characters (its own box drawing, the shifted-space dot and the solid blocks) are at U+F000 + their byte, so byte `0x7F` is U+F07F. Code page 437 characters like Ç and ░ are also at their normal Unicode places.

## Licence

- **The glyph data** is from TempleOS by Terry A. Davis. TempleOS is public domain, and `Doc/Credits.DD` says `FontStd.HC` was taken from FreeDOS and is public domain.
- **The palette** (`GrPalette.HC`) is from TempleOS, public domain.
- **The logo** (`TempleOS-logo.png`), which the sword comes from, is TempleOS's own logo and public domain like the rest of TempleOS.
- **This project and the fonts it makes** are dedicated to the public domain under the Unlicense (see `LICENSE`).
- TempleOS's Cyrillic font is not used; its credits say it was taken without permission.
- github.com/rendello/templeos_font was not used or copied. This project was written separately.
