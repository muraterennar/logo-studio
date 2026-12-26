#!/usr/bin/env python3
"""Export a finished logo SVG as PNGs and, for a square icon, a favicon set.

Usage:
  export.py <logo.svg> --out <dir> [--name acme-lockup] [--sizes 512,1024,2048]
  export.py <icon.svg> --out <dir> --favicon [--bg "#ffffff"]

Without --favicon: copies the SVG and writes <name>-<width>.png (transparent)
for each width; height follows the SVG's aspect ratio.

With --favicon (icon must be square): writes favicon.svg, favicon.ico
(16/32/48), favicon-16.png, favicon-32.png, icon-192.png, icon-512.png and
apple-touch-icon.png (180px, flattened onto --bg because iOS paints
transparency black), and prints the HTML tags to paste into <head>.
"""
import argparse
import shutil
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402


def write_ico(pngs, out):
    """ICO container holding the PNGs as-is (supported by every current browser)."""
    blobs = [(render.png_size(p), Path(p).read_bytes()) for p in pngs]
    head = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries, data = b"", b""
    for (w, h), blob in blobs:
        entries += struct.pack("<BBBBHHII", w % 256, h % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        data += blob
    Path(out).write_bytes(head + entries + data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("svg")
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", help="base filename (default: the SVG's name)")
    ap.add_argument("--sizes", default="512,1024,2048", help="PNG widths in px")
    ap.add_argument("--favicon", action="store_true")
    ap.add_argument("--bg", default="#ffffff", help="background for apple-touch-icon")
    a = ap.parse_args()

    if not render.COLOR_RE.match(a.bg):
        sys.exit("--bg must be a hex color like #ffffff")
    svg = Path(a.svg).resolve()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    w, h = render.svg_size(svg)
    made, used = [], "none"

    if a.favicon:
        if abs(w - h) / max(w, h) > 0.02:
            sys.exit("--favicon needs a square SVG; this one is %gx%g. Use the icon variant." % (w, h))
        shutil.copyfile(str(svg), str(out / "favicon.svg"))
        made.append("favicon.svg")
        for size, fname in ((16, "favicon-16.png"), (32, "favicon-32.png"), (48, "favicon-48.png"),
                            (192, "icon-192.png"), (512, "icon-512.png")):
            used = render.render_svg(svg, out / fname, size, size)
            made.append(fname)
        render.render_svg(svg, out / "apple-touch-icon.png", 180, 180, bg=a.bg)
        made.append("apple-touch-icon.png")
        write_ico([out / "favicon-16.png", out / "favicon-32.png", out / "favicon-48.png"],
                  out / "favicon.ico")
        (out / "favicon-48.png").unlink()
        made.remove("favicon-48.png")
        made.append("favicon.ico")
        print("renderer: %s" % used)
        print("wrote to %s: %s" % (out, ", ".join(made)))
        print('\n<link rel="icon" href="/favicon.ico" sizes="48x48">\n'
              '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
              '<link rel="apple-touch-icon" href="/apple-touch-icon.png">')
        return

    name = a.name or svg.stem
    if (out / (name + ".svg")).resolve() != svg:
        shutil.copyfile(str(svg), str(out / (name + ".svg")))
    made.append(name + ".svg")
    for width in [int(s) for s in a.sizes.split(",") if s.strip()]:
        fname = "%s-%d.png" % (name, width)
        used = render.render_svg(svg, out / fname, width)
        made.append(fname)
    print("renderer: %s" % used)
    print("wrote to %s: %s" % (out, ", ".join(made)))


if __name__ == "__main__":
    main()
