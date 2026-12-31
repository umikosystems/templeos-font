# TempleOS Font Generator

<div align="center">
    <img src="assets/examples/templeos-font-transparent.png" alt="TempleOS Font Generator" width="40%">

**A TempleOS Font Generator**

</div>

Converts TempleOS's system font into font files you can install on any computer, directly from the 256 HolyC numbers in TempleOS's `Kernel/FontStd.HC`.

It creates two fonts:
- **TempleOS**, the exact 8x8 font, as TTF, OTF, WOFF, WOFF2, BDF and PSF.
- **TempleOS Halo**, a softer display version of the same letters for titles.

It can also draw title art in the TempleOS logo's colors, with the logo's own sword and a halo. Check `assets/examples` for examples of this.

## Setup

First, install the dependencies required for the project:

```bash
python3 -m venv venv/
source /venv/bin/activate
pip install -r requirements.txt
```

NOTE: This project requires Python 3.10 or newer

## Build The Fonts

First, you have to run the `main.py` with no arguments. This will build the fonts for you.

```sh
python3 main.py
```

If for some reason you don't have the HolyC files for the fonts, you can download them using `python3 main.py --fetch`. The script downloads the HolyC files and verifies their hashes.

## Generate Logo

Just provide your text and the script will automatically generate a transparent version of your text in the TempleOS font. There is also options for `--no-halo` and `--no-sword`, which remove the halo and sword from the PNG. You can find these fonts in `dist/title/titlename-transparent.png`.

```sh
python3 main.py --title "TempleOS"
```

All available options:

| Option | What it does |
| ---------------------------- | ------------------------- |
| `--title "Text"`             | The title to draw         |
| `--no-sword`                 | Remove the sword          |
| `--no-halo`                  | Remove the halo           |
| `--width 2560 --height 1440` | Image size in pixels      |
| `--out path/name.png`        | Where to export the image |

If you want to install the fonts, you can just double-click or right click on most systems. They're all just normal font files. Enjoy!
