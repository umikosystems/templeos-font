#!/usr/bin/env python3

"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

main.py
The build script

Build the TempleOS fonts and check them, or draw title art with them.

    python3 main.py                     Build and check the fonts into dist/fonts
    python3 main.py --fetch             Download the TempleOS source files first
    python3 main.py --title "TempleOS"   Draw title art into dist/title

See README.md for how to install the fonts.
"""

import argparse
import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src import fontbuild, hcparse, title, verify  # noqa: E402

VERSION = "1.000"
TEMPLEOS_COMMIT = "c26482bb6ad3f80106d28504ec5db3c6a360732c"
TEMPLEOS_RAW = (
    f"https://raw.githubusercontent.com/cia-foundation/TempleOS/{TEMPLEOS_COMMIT}"
)
SOURCES = {
    "FontStd.HC": (
        "Kernel/FontStd.HC",
        "dece99330479ea6283de2bf2bad9d756ab1b1a0a6ab2a2da25e4198e3d388729",
    ),
    "GrPalette.HC": (
        "Adam/Gr/GrPalette.HC",
        "c966e949aeb6cbf45aab2410c6ae0f921feab860dc103f52224eaa585bf3e2b5",
    ),
}

COPYRIGHT = "Glyphs from TempleOS, the operating system created by Terry A. Davis, which TempleOS credits to FreeDOS. Both are public domain. Font generator created by Umiko Systems (https://github.com/umikosystems/templeos-font)."
LICENSE = "Public domain. The glyph data is public domain, and this font file is dedicated to the public domain too. Use, change and share it freely."


def fetch_sources(dest):
    dest.mkdir(parents=True, exist_ok=True)
    for name, (path, sha) in SOURCES.items():
        url = f"{TEMPLEOS_RAW}/{path}"
        print(f"fetch {url}")
        data = urllib.request.urlopen(url, timeout=60).read()
        got = hashlib.sha256(data).hexdigest()

        if got != sha:
            raise SystemExit(f"{name}: sha256 {got} does not match the pinned {sha}")

        (dest / name).write_bytes(data)


def exact_spec(glyphs):
    return fontbuild.FontSpec(
        family="TempleOS",
        style="Regular",
        version=VERSION,
        glyphs=glyphs,
        pixel=128,
        ascent_px=7,
        advance_px=8,
        copyright=COPYRIGHT,
        license=LICENSE,
        description="Exact 8x8 TempleOS system font, generated from Kernel/FontStd.HC.",
        designer="Terry A. Davis (TempleOS), FreeDOS",
    )


def halo_spec(glyphs):
    return fontbuild.FontSpec(
        family="TempleOS Halo",
        style="Regular",
        version=VERSION,
        glyphs=glyphs,
        pixel=128,
        ascent_px=7,
        advance_px=8,
        convex_radius=60,
        concave_radius=30,
        proportional=True,
        side_bearing=64,
        space_px=4,
        copyright=COPYRIGHT,
        license=LICENSE,
        description=(
            "Display font for titles: the TempleOS 8x8 glyphs with soft rounded "
            "pixels and tighter proportional spacing."
        ),
        designer="Terry A. Davis (TempleOS), FreeDOS",
    )


def build_fonts(src, dist, colors):
    """Build every font file into dist/fonts with a progress bar, then check them all"""
    fonts = dist / "fonts"
    shutil.rmtree(fonts, ignore_errors=True)
    glyphs = hcparse.read_glyphs(src / "FontStd.HC")
    values = hcparse.read_values(src / "FontStd.HC")
    bar = verify.Progress(4 * 256 + 256 + 4 * 256 + 2 * 4 * 2 * 256 + 3, colors)
    failures = []

    def tick(label):
        return lambda: bar.step(label)

    def check(label, problems):
        if problems:
            failures.append((label, problems))

    bar.step("Building TempleOS", 0)
    exact = fontbuild.save_all(exact_spec(glyphs), fonts, "TempleOS-Regular")
    bar.step("Building TempleOS bitmaps", 256)
    fontbuild.write_bdf(
        fonts / "TempleOS-8x8.bdf",
        glyphs,
        "TempleOS",
        7,
        VERSION,
        "Public domain, from TempleOS Kernel/FontStd.HC",
    )
    fontbuild.write_psf2(fonts / "TempleOS-8x8.psf", glyphs)
    bar.step("Building TempleOS Halo", 512)
    halo = fontbuild.save_all(halo_spec(glyphs), fonts, "TempleOSHalo-Regular")
    bar.step("Checking FontStd.HC round trip", 256)
    check(
        "Bitmaps turn back into the exact U64 values in FontStd.HC",
        verify.check_round_trip(values, glyphs),
    )
    bar.step("Checking FontStd.HC round trip", 256)

    for kind in ("ttf", "otf", "woff", "woff2"):
        label = f"Checking {exact[kind].name}"
        check(
            f"{exact[kind].name}: outlines match every pixel of all 256 glyphs",
            verify.check_outlines(exact[kind], glyphs, 7, tick=tick(label)),
        )

    for kind in ("ttf", "otf"):
        label = f"Drawing {exact[kind].name} in FreeType"
        check(
            f"{exact[kind].name}: FreeType output equals the bitmaps at 8, 16, 24 and 32 px",
            verify.check_freetype(exact[kind], glyphs, 7, tick=tick(label)),
        )

    check(
        "TempleOS-8x8.bdf matches", verify.check_bdf(fonts / "TempleOS-8x8.bdf", glyphs)
    )
    check(
        "TempleOS-8x8.psf matches", verify.check_psf(fonts / "TempleOS-8x8.psf", glyphs)
    )
    check("TempleOS Halo files load and have all 256 glyphs", verify.check_halo(halo))
    bar.finish("Failed" if failures else "Done", failures)

    if failures:
        raise SystemExit(f"{len(failures)} check(s) failed")

    print(f"Fonts successfully generated. The fonts are available in {fonts}")


def build_title(args, dist, colors):
    """
    Draw the title art, and the same art with no background cropped to what is drawn
    """

    spec = title.TitleSpec(
        text=args.title,
        width=args.width,
        height=args.height,
        sword=not args.no_sword,
        halo=not args.no_halo,
        logo_path=str(Path(args.source) / "TempleOS_Logo.png"),
    )
    slug = (
        "".join(c.lower() if c.isalnum() else "-" for c in args.title).strip("-")
        or "title"
    )
    out = Path(args.out) if args.out else dist / "title" / f"{slug}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    font = dist / "fonts" / "TempleOSHalo-Regular.ttf"
    title.render(spec, font, colors).save(out)
    spec.transparent = True
    clear = title.render(spec, font, colors)
    clear.crop(clear.getbbox()).save(out.with_name(out.stem + "-transparent.png"))
    print(f"Title art is in {out}")


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--source",
        default=str(ROOT / "FontSource"),
        help="folder with FontStd.HC and GrPalette.HC",
    )
    ap.add_argument("--dist", default=str(ROOT / "dist"), help="output folder")
    ap.add_argument(
        "--fetch",
        action="store_true",
        help="download the pinned TempleOS source files first",
    )
    ap.add_argument(
        "--title",
        default="",
        help="draw title art with this text instead of building the fonts",
    )
    ap.add_argument(
        "--no-sword", action="store_true", help="title art without the sword"
    )
    ap.add_argument("--no-halo", action="store_true", help="title art without the halo")
    ap.add_argument("--width", type=int, default=2560, help="title art width in pixels")
    ap.add_argument(
        "--height", type=int, default=1440, help="title art height in pixels"
    )
    ap.add_argument(
        "--out", default="", help="title art path (default dist/title/<title>.png)"
    )
    args = ap.parse_args()
    src, dist = Path(args.source), Path(args.dist)

    if args.fetch:
        fetch_sources(src)

    colors = hcparse.read_palette(src / "GrPalette.HC")

    # Title art needs the TempleOS Halo font, so build the fonts first when it's missing
    if not args.title or not (dist / "fonts" / "TempleOSHalo-Regular.ttf").exists():
        build_fonts(src, dist, colors)

    if args.title:
        build_title(args, dist, colors)


if __name__ == "__main__":
    main()
