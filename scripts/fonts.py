#!/usr/bin/env python3
"""Find installed fonts, and turn SVG <text> into paths so a logo no longer
depends on the font being installed. Needs the fontTools package.

Usage:
  fonts.py list [query] [--text "Çağrı Lojistik"]
      Installed fonts whose family matches query. --text keeps only fonts that
      contain every character of the brand name (catches fonts missing ğ ş İ ı).

  fonts.py outline <in.svg> -o <out.svg> --font <file> [--font "Family=<file>"]
      Replace every <text> with a <path>. A bare --font is the default for all
      text; "Family=file" maps one font-family name. For a font collection
      (.ttc) append #index as shown by `list`. For a variable font the weight
      comes from the text's font-weight.

Outlining handles single-line text placed by x/y on the baseline, with
font-size, font-weight, letter-spacing, text-anchor and transform. It applies
the font's pair kerning but not ligatures or other substitutions.
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from fontTools.ttLib import TTFont, TTCollection
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
except ImportError:
    sys.exit("fontTools is required: pip install fonttools")

import logging
logging.getLogger("fontTools").setLevel(logging.ERROR)  # system fonts trip harmless warnings

SVG = "http://www.w3.org/2000/svg"
FONT_DIRS = [
    "/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts",
    "~/Library/Fonts", "/usr/share/fonts", "/usr/local/share/fonts", "~/.fonts",
    "~/.local/share/fonts", r"C:\Windows\Fonts", r"~\AppData\Local\Microsoft\Windows\Fonts",
]
FONT_EXT = {".ttf", ".otf", ".ttc", ".otc"}
DROP = {"x", "y", "dx", "dy", "text-anchor", "letter-spacing", "word-spacing", "textLength",
        "lengthAdjust", "dominant-baseline", "alignment-baseline", "font", "font-family",
        "font-size", "font-weight", "font-style", "font-variant", "font-stretch",
        "font-kerning", "font-feature-settings", "font-variation-settings",
        "{http://www.w3.org/XML/1998/namespace}space"}


def open_font(spec):
    path, _, idx = str(spec).partition("#")
    return TTFont(os.path.expanduser(path), fontNumber=int(idx) if idx else 0, lazy=True)


# ---------------------------------------------------------------- list

def font_faces(path):
    try:
        if path.suffix.lower() in (".ttc", ".otc"):
            n = len(TTCollection(str(path), lazy=True).fonts)
            return [(TTFont(str(path), fontNumber=i, lazy=True), "%s#%d" % (path, i)) for i in range(n)]
        return [(TTFont(str(path), lazy=True), str(path))]
    except Exception:
        return []


def cmd_list(a):
    need = set(ord(c) for c in (a.text or "") if not c.isspace())
    q = (a.query or "").lower()
    rows = []
    for d in FONT_DIRS:
        root = Path(os.path.expanduser(d))
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() not in FONT_EXT:
                continue
            for font, spec in font_faces(path):
                try:
                    name = font["name"]
                    family = name.getBestFamilyName() or path.stem
                    style = name.getBestSubFamilyName() or ""
                    if family.startswith(".") or (q and q not in family.lower()):
                        continue
                    if need and not need <= set(font.getBestCmap() or {}):
                        continue
                    var = ""
                    if "fvar" in font:
                        var = "  [variable: %s]" % ", ".join(
                            "%s %g-%g" % (x.axisTag, x.minValue, x.maxValue) for x in font["fvar"].axes)
                    rows.append((family, style, spec, var))
                except Exception:
                    continue
    for family, style, spec, var in sorted(set(rows)):
        print("%s | %s | %s%s" % (family, style, spec, var))
    if not rows:
        print("no matching fonts")


# ---------------------------------------------------------------- outline

def kerner(font):
    """Return f(left, right) -> x adjustment in font units, from GPOS 'kern'."""
    lookups = []
    try:
        gpos = font["GPOS"].table
        wanted = set()
        for rec in gpos.FeatureList.FeatureRecord:
            if rec.FeatureTag == "kern":
                wanted.update(rec.Feature.LookupListIndex)
        for i in sorted(wanted):
            subs = []
            for st in gpos.LookupList.Lookup[i].SubTable:
                st = getattr(st, "ExtSubTable", st)
                if type(st).__name__ == "PairPos":
                    subs.append((st, {g: n for n, g in enumerate(st.Coverage.glyphs)}))
            if subs:
                lookups.append(subs)
    except (KeyError, AttributeError):
        pass

    def kern(left, right):
        total = 0
        for subs in lookups:
            for st, cov in subs:
                if left not in cov:
                    continue
                if st.Format == 1:
                    rec = next((r for r in st.PairSet[cov[left]].PairValueRecord
                                if r.SecondGlyph == right), None)
                    if rec is None:
                        continue
                    value = rec.Value1
                else:
                    c1 = st.ClassDef1.classDefs.get(left, 0)
                    c2 = st.ClassDef2.classDefs.get(right, 0)
                    value = st.Class1Record[c1].Class2Record[c2].Value1
                total += (getattr(value, "XAdvance", 0) or 0) if value is not None else 0
                break
        return total
    return kern


def parse_style(s):
    out = {}
    for part in (s or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def prop(el, parents, name, default=None):
    """Resolve an inherited presentation property (style beats attribute)."""
    node = el
    while node is not None:
        st = parse_style(node.get("style"))
        if name in st:
            return st[name]
        if node.get(name) is not None:
            return node.get(name)
        node = parents.get(node)
    return default


def num(v, default=0.0):
    m = re.match(r"\s*(-?[\d.]+(?:e-?\d+)?)", str(v if v is not None else ""))
    return float(m.group(1)) if m else default


def weight_of(v):
    v = (v or "400").strip().lower()
    return {"normal": 400.0, "bold": 700.0}.get(v, num(v, 400.0))


class Fonts:
    def __init__(self, specs):
        self.default, self.by_family, self.cache = None, {}, {}
        for s in specs:
            fam, eq, path = s.partition("=")
            if eq and not os.path.exists(os.path.expanduser(s.partition("#")[0])):
                self.by_family[fam.strip().strip("'\"").lower()] = path.strip()
            else:
                self.default = s

    def get(self, family, weight):
        spec = None
        for fam in (family or "").split(","):
            spec = self.by_family.get(fam.strip().strip("'\"").lower())
            if spec:
                break
        spec = spec or self.default
        if not spec:
            sys.exit("no font given for font-family %r (use --font <file> or --font \"%s=<file>\")"
                     % (family, (family or "Family").split(",")[0].strip()))
        key = (spec, weight)
        if key not in self.cache:
            font = open_font(spec)
            if "fvar" in font:
                from fontTools.varLib import instancer
                loc = {}
                for ax in font["fvar"].axes:
                    if ax.axisTag == "wght":
                        loc["wght"] = min(max(weight, ax.minValue), ax.maxValue)
                font = instancer.instantiateVariableFont(open_font(spec), loc) if loc else font
            self.cache[key] = (font, font.getGlyphSet(), font.getBestCmap() or {}, kerner(font))
        return self.cache[key]


def outline_text(el, parents, fonts, warn):
    text = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
    for child in el.iter():
        if child is not el and any(child.get(k) for k in ("x", "y", "dx", "dy")):
            warn("<tspan> positioning is ignored in %r; use one <text> per line" % text)
    baseline = prop(el, parents, "dominant-baseline")
    if baseline and baseline not in ("auto", "alphabetic"):
        warn("dominant-baseline=%s is ignored in %r; set y to the baseline" % (baseline, text))
    size = num(prop(el, parents, "font-size"), 16.0)
    font, glyphs, cmap, kern = fonts.get(prop(el, parents, "font-family"),
                                         weight_of(prop(el, parents, "font-weight")))
    scale = size / font["head"].unitsPerEm
    ls = prop(el, parents, "letter-spacing") or "0"
    spacing = num(ls) * (size if ls.strip().endswith("em") else 1.0)

    names = []
    for ch in text:
        g = cmap.get(ord(ch))
        if g is None:
            warn("font has no glyph for %r (U+%04X) in %r" % (ch, ord(ch), text))
            g = ".notdef"
        names.append(g)
    xs, x = [], 0.0
    for i, g in enumerate(names):
        if i:
            x += kern(names[i - 1], g) * scale + spacing
        xs.append(x)
        x += glyphs[g].width * scale
    width = x
    anchor = prop(el, parents, "text-anchor", "start")
    x0 = num(el.get("x")) + num(el.get("dx"))
    y0 = num(el.get("y")) + num(el.get("dy"))
    if anchor == "middle":
        x0 -= width / 2
    elif anchor == "end":
        x0 -= width

    pen = SVGPathPen(glyphs, ntos=lambda v: ("%.2f" % v).rstrip("0").rstrip("."))
    for g, gx in zip(names, xs):
        glyphs[g].draw(TransformPen(pen, (scale, 0, 0, -scale, x0 + gx, y0)))

    path = ET.Element("{%s}path" % SVG)
    for k, v in el.attrib.items():
        if k == "style":
            kept = ";".join("%s:%s" % kv for kv in parse_style(v).items() if kv[0] not in DROP)
            if kept:
                path.set("style", kept)
        elif k not in DROP:
            path.set(k, v)
    if path.get("fill") is None and "fill" not in parse_style(path.get("style")):
        fill = prop(el, parents, "fill")
        if fill:
            path.set("fill", fill)
    path.set("aria-label", text)
    path.set("d", pen.getCommands())
    path.tail = el.tail
    return path


def cmd_outline(a):
    ET.register_namespace("", SVG)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    if re.search(r"<!DOCTYPE|<!ENTITY", Path(a.svg).read_text(encoding="utf-8", errors="replace"), re.I):
        sys.exit("refusing an SVG with a DOCTYPE/ENTITY declaration: %s" % a.svg)
    tree = ET.parse(a.svg)
    root = tree.getroot()
    parents = {c: p for p in root.iter() for c in p}
    fonts = Fonts(a.font)
    warnings = []
    texts = [e for e in root.iter("{%s}text" % SVG)]
    for el in texts:
        parent = parents[el]
        parent[list(parent).index(el)] = outline_text(el, parents, fonts, warnings.append)
    tree.write(a.out, encoding="utf-8", xml_declaration=False)
    print("outlined %d text element(s) -> %s" % (len(texts), a.out))
    for w in warnings:
        print("WARNING: " + w)
    if warnings:
        sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("query", nargs="?")
    p.add_argument("--text")
    p.set_defaults(fn=cmd_list)
    p = sub.add_parser("outline")
    p.add_argument("svg")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--font", action="append", required=True)
    p.set_defaults(fn=cmd_outline)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
