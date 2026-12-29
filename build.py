#!/usr/bin/env python3
"""
TempleOS Font Generator | Created by Umiko Systems (https://github.com/umikosystems)

Generate the TempleOS fonts, check them, and draw the previews and title art.

    python3 build.py                 Build everything into dist/
    python3 build.py --fetch         Download the TempleOS source files first
    python3 build.py --title-only --title "HolyPSP" --tagline "PSP on TempleOS"
                                     Only draw a title image (fonts must exist)

See README.md for the options and how to install the fonts.
"""

import argparse
import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from templeosfont import bitmapfonts, fontbuild, hcparse, palette, preview, title, verify  # noqa: E402

VERSION = "1.000"
TEMPLEOS_COMMIT = "c26482bb6ad3f80106d28504ec5db3c6a360732c"
TEMPLEOS_RAW = f"https://raw.githubusercontent.com/cia-foundation/TempleOS/{TEMPLEOS_COMMIT}"
SOURCES = {
    "FontStd.HC": ("Kernel/FontStd.HC",
                   "dece99330479ea6283de2bf2bad9d756ab1b1a0a6ab2a2da25e4198e3d388729"),
    "GrPalette.HC": ("Adam/Gr/GrPalette.HC",
                     "c966e949aeb6cbf45aab2410c6ae0f921feab860dc103f52224eaa585bf3e2b5"),
}

COPYRIGHT = ("Glyphs from TempleOS by Terry A. Davis (Kernel/FontStd.HC), which TempleOS "
             "credits to FreeDOS. Both are public domain.")
LICENSE = ("Public domain. The glyph data is public domain, and this font file is dedicated "
           "to the public domain too: use, change and share it freely.")

SAMPLE_LINES = [
    "TempleOS V5.03",
    "",
    "U0 Hello()",
    "{",
    '  "In the beginning God created\\n";',
    "  I64 i;",
    "",
    "  for (i=0;i<3;i++) {",
    '    "%d: Holy C\\n",i;',
    "  }",
    "}",
    "// box: \xda\xc4\xc4\xbf \xc9\xcd\xcd\xbb  shade: \xb0\xb1\xb2\xdb",
    "C:/Home>Hello;",
]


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
        family="TempleOS", style="Regular", version=VERSION, glyphs=glyphs,
        pixel=128, ascent_px=7, advance_px=8,
        copyright=COPYRIGHT, license=LICENSE,
        description="Exact 8x8 TempleOS system font, generated from Kernel/FontStd.HC.",
        designer="Terry A. Davis (TempleOS), FreeDOS",
    )


def halo_spec(glyphs):
    return fontbuild.FontSpec(
        family="TempleOS Halo", style="Regular", version=VERSION, glyphs=glyphs,
        pixel=128, ascent_px=7, advance_px=8,
        convex_radius=60, concave_radius=30,
        proportional=True, side_bearing=64, space_px=4,
        copyright=COPYRIGHT, license=LICENSE,
        description=("Display font for titles: the TempleOS 8x8 glyphs with soft rounded "
                     "pixels and tighter proportional spacing."),
        designer="Terry A. Davis (TempleOS), FreeDOS",
    )


def build_fonts(src, dist):
    fonts = dist / "fonts"
    glyphs = hcparse.read_glyphs(src / "FontStd.HC")
    exact = fontbuild.save_all(exact_spec(glyphs), fonts, "TempleOS-Regular")
    bitmapfonts.write_bdf(fonts / "TempleOS-8x8.bdf", glyphs, "TempleOS", 7, VERSION,
                          "Public domain, from TempleOS Kernel/FontStd.HC")
    bitmapfonts.write_psf2(fonts / "TempleOS-8x8.psf", glyphs)
    halo = fontbuild.save_all(halo_spec(glyphs), fonts, "TempleOSHalo-Regular")
    return glyphs, exact, halo


def run_checks(src, dist, glyphs, exact, halo):
    values = hcparse.read_values(src / "FontStd.HC")
    fonts = dist / "fonts"
    rep = verify.Report()
    rep.check("Bitmaps turn back into the exact U64 values in FontStd.HC",
              verify.check_round_trip(values, glyphs))
    for kind in ("ttf", "otf", "woff", "woff2"):
        rep.check(f"{exact[kind].name}: outlines match every pixel of all 256 glyphs",
                  verify.check_outlines(exact[kind], glyphs, 7))
    for kind in ("ttf", "otf"):
        rep.check(f"{exact[kind].name}: FreeType output equals the bitmaps at 8, 16, 24 and 32 px",
                  verify.check_freetype(exact[kind], glyphs, 7))
    rep.check("TempleOS-8x8.bdf matches", verify.check_bdf(fonts / "TempleOS-8x8.bdf", glyphs))
    rep.check("TempleOS-8x8.psf matches", verify.check_psf(fonts / "TempleOS-8x8.psf", glyphs))
    problems = []
    for kind in ("ttf", "otf"):
        try:
            from fontTools.ttLib import TTFont

            f = TTFont(halo[kind])
            if len(f.getGlyphOrder()) != 257:
                problems.append(f"{halo[kind].name}: {len(f.getGlyphOrder())} glyphs")
        except Exception as e:  # noqa: BLE001
            problems.append(f"{halo[kind].name}: {e}")
    rep.check("TempleOS Halo files load and have all 256 glyphs", problems)
    (dist / "verification.txt").write_text(rep.text())
    print(rep.text(), end="")
    return rep.ok


def build_previews(src, dist, glyphs, exact, halo, colors):
    out = dist / "previews"
    out.mkdir(parents=True, exist_ok=True)
    preview.charset_sheet(out / "charset.png", exact["ttf"], colors)
    same = preview.proof_sheet(out / "proof.png", glyphs, exact["ttf"], colors)
    preview.sample_sheet(out / "sample-2x.png", exact["ttf"], colors, SAMPLE_LINES, scale=2)
    preview.sample_sheet(out / "sample-3x.png", exact["ttf"], colors, SAMPLE_LINES, scale=3)
    preview.halo_specimen(out / "halo-specimen.png", halo["ttf"], colors, [
        "ABCDEFGHIJKLM", "NOPQRSTUVWXYZ", "abcdefghijklm", "nopqrstuvwxyz",
        "0123456789 !?&", "TempleOS HolyC",
    ])
    return same


def build_title(args, dist, colors):
    fonts = dist / "fonts"
    spec = title.TitleSpec(
        text=args.title, tagline=args.tagline, command=args.command,
        width=args.width, height=args.height, theme=args.theme,
        logo_path=str(Path(args.source) / "TempleOS-logo.png"),
        sword=not args.no_sword, halo=not args.no_halo, sparkles=not args.no_sparkles,
        glow=not args.no_glow, bounce=not args.no_bounce, frame=not args.no_frame,
    )
    if args.gradient:
        spec.gradient = args.gradient.split(",")
    out = Path(args.out) if args.out else dist / "title" / f"{_slug(args.title)}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    art = title.render(spec, fonts / "TempleOSHalo-Regular.ttf", fonts / "TempleOS-Regular.ttf", colors)
    art.save(out)
    spec.transparent = True
    clear = title.render(spec, fonts / "TempleOSHalo-Regular.ttf", fonts / "TempleOS-Regular.ttf", colors)
    clear = clear.crop(clear.getbbox())
    clear.save(out.with_name(out.stem + "-transparent.png"))
    print(f"title art: {out}")


def _slug(s):
    return "".join(c.lower() if c.isalnum() else "-" for c in s).strip("-") or "title"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", default=str(ROOT / "source"), help="folder with FontStd.HC and GrPalette.HC")
    ap.add_argument("--dist", default=str(ROOT / "dist"), help="output folder")
    ap.add_argument("--fetch", action="store_true", help="download the pinned TempleOS source files first")
    ap.add_argument("--title-only", action="store_true", help="only draw the title art")
    ap.add_argument("--title", default="TempleOS")
    ap.add_argument("--tagline", default="God's official temple")
    ap.add_argument("--command", default="", help='text for the pill under the tagline, e.g. "C:/Home>Dir;"')
    ap.add_argument("--theme", default="logo", choices=sorted(title.THEMES),
                    help="logo: TempleOS logo colors and sword (default); pastel: the first version")
    ap.add_argument("--gradient", default="", help="comma-separated TempleOS color names for the title fill")
    ap.add_argument("--width", type=int, default=2560)
    ap.add_argument("--height", type=int, default=1440)
    ap.add_argument("--out", default="", help="title image path (default dist/title/<title>.png)")
    for flag in ("sword", "halo", "sparkles", "glow", "bounce", "frame"):
        ap.add_argument(f"--no-{flag}", action="store_true")
    args = ap.parse_args()

    src, dist = Path(args.source), Path(args.dist)
    if args.fetch:
        fetch_sources(src)
    colors = palette.read_palette(src / "GrPalette.HC")
    if args.title_only:
        build_title(args, dist, colors)
        return
    if dist.exists():
        shutil.rmtree(dist / "fonts", ignore_errors=True)
    glyphs, exact, halo = build_fonts(src, dist)
    ok = run_checks(src, dist, glyphs, exact, halo)
    build_previews(src, dist, glyphs, exact, halo, colors)
    build_title(args, dist, colors)
    # Two more examples: another title, and the first (pastel) color theme
    for extra in (["--title", "HolyPSP", "--tagline", "PSP games on TempleOS"],
                  ["--theme", "pastel", "--out", str(dist / "title" / "templeos-pastel.png")]):
        build_title(ap.parse_args(sys.argv[1:] + extra), dist, colors)
    if not ok:
        raise SystemExit("some checks failed, see dist/verification.txt")


if __name__ == "__main__":
    main()
