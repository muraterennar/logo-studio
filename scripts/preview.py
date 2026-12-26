#!/usr/bin/env python3
"""Build preview.html for a folder of logo concepts, and optionally screenshot it.

Usage:
  preview.py <project-dir> [--brand "#2F6FF5"] [--name "Acme"] [--lang en|tr|de]
             [--shots]

<project-dir>/concepts/ holds files named NN-<variant>.svg, e.g.
  01-icon.svg  01-lockup.svg  01-wordmark.svg  01-icon-ondark.svg
NN groups files into one concept. A "-ondark" file, when present, is what the
dark panel shows instead of the base file. The concept's heading and note come
from the <title> and <desc> elements of its SVGs.

--shots writes <project-dir>/shots/NN.png, one image per concept, so the
concepts can be looked at (and critiqued) before the user sees them.
"""
import argparse
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import i18n  # noqa: E402
import render  # noqa: E402

ORDER = ["lockup", "icon", "wordmark"]
def labels(lang):
    """Sheet labels, from the app's language file."""
    t = lambda key: i18n.t(key, lang)  # noqa: E731
    return {"light": t("bg.light"), "dark": t("bg.dark"), "small": t("pv.small"), "mono": t("bg.mono"),
            "onbrand": t("pv.onbrand"), "concept": t("sheet.concept").replace("{id}", "").strip(),
            "empty": t("pv.empty"), "heading": t("pv.heading")}


NAME_RE = re.compile(r"^(\d+)-([a-z0-9]+?)(-ondark)?\.svg$", re.I)


def meta(svg_path, tag):
    m = re.search(r"<%s[^>]*>(.*?)</%s>" % (tag, tag),
                  svg_path.read_text(encoding="utf-8", errors="replace"), re.S)
    return html.unescape(re.sub(r"\s+", " ", m.group(1)).strip()) if m else ""


def collect(concepts_dir):
    groups = {}
    for f in sorted(concepts_dir.glob("*.svg")):
        m = NAME_RE.match(f.name)
        if not m:
            sys.stderr.write("skipping %s (expected NN-variant.svg)\n" % f.name)
            continue
        num, variant, ondark = m.group(1), m.group(2).lower(), bool(m.group(3))
        v = groups.setdefault(num, {}).setdefault(variant, {})
        v["dark" if ondark else "base"] = f
    return groups


def img(path, cls="", style=""):
    return '<img src="concepts/%s" class="%s" style="%s" alt="">' % (
        html.escape(path.name), cls, style)


def build(project, brand, name, lang):
    t = labels(lang)
    groups = collect(project / "concepts")
    cards = []
    for num in sorted(groups):
        variants = groups[num]
        keys = [k for k in ORDER if k in variants] + sorted(k for k in variants if k not in ORDER)
        keys = [k for k in keys if "base" in variants[k]]
        if not keys:
            continue
        first = variants[keys[0]]["base"]
        title = next((meta(variants[k]["base"], "title") for k in keys
                      if meta(variants[k]["base"], "title")), "")
        desc = next((meta(variants[k]["base"], "desc") for k in keys
                     if meta(variants[k]["base"], "desc")), "")
        rows = []
        for k in keys:
            base = variants[k]["base"]
            dark = variants[k].get("dark", base)
            try:
                w, h = render.svg_size(base)
            except ValueError:
                w, h = 1.0, 1.0          # a broken file still gets a panel, so the fault is visible
            shape = "wide" if w / h > 1.6 else "square"
            rows.append(
                '<div class="pair"><div class="panel light %s">%s<span>%s · %s</span></div>'
                '<div class="panel dark %s">%s<span>%s · %s</span></div></div>'
                % (shape, img(base), k, t["light"], shape, img(dark), k, t["dark"]))
        small_src = variants.get("icon", variants[keys[0]])
        sb, sd = small_src["base"], small_src.get("dark", small_src["base"])
        sizes = "".join(img(sb, style="height:%dpx" % s) for s in (64, 32, 16))
        sizes_d = "".join(img(sd, style="height:%dpx" % s) for s in (64, 32, 16))
        mono_src = variants[keys[0]]["base"]
        rows.append(
            '<div class="quad">'
            '<div class="panel light strip">%s<span>%s</span></div>'
            '<div class="panel dark strip">%s<span>%s</span></div>'
            '<div class="panel light strip">%s<span>%s</span></div>'
            '<div class="panel brand strip">%s<span>%s</span></div></div>'
            % (sizes, t["small"], sizes_d, t["small"],
               img(mono_src, "black"), t["mono"], img(mono_src, "white"), t["onbrand"]))
        cards.append(
            '<section class="card" data-id="%s"><header><b>%s %s</b><h2>%s</h2><p>%s</p></header>%s</section>'
            % (num, t["concept"], num, html.escape(title or first.stem), html.escape(desc), "".join(rows)))
    body = "".join(cards) or "<p>%s</p>" % t["empty"]
    page = PAGE.replace("__BRAND__", brand).replace("__LANG__", lang)
    page = page.replace("__TITLE__", html.escape((name + " — " if name else "") + t["heading"]))
    page = page.replace("__BODY__", body)
    (project / "preview.html").write_text(page, encoding="utf-8")
    return sorted(groups)


PAGE = """<!doctype html>
<html lang="__LANG__"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
*{box-sizing:border-box}
body{margin:0;padding:32px;background:#ecebe7;color:#1c1b19;
  font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
h1{font-size:20px;font-weight:600;margin:0 0 24px}
.card{max-width:1240px;margin:0 auto 32px;padding:24px;background:#f8f7f4;border-radius:14px;
  border:1px solid #dcdad3}
.card header{margin-bottom:16px}
.card b{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#77746c;font-weight:600}
.card h2{font-size:20px;margin:2px 0 4px;font-weight:650}
.card p{margin:0;color:#57544d;max-width:70ch}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px}
.quad{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.panel{position:relative;border-radius:10px;display:flex;align-items:center;justify-content:center;
  gap:22px;padding:36px 28px 44px;min-height:220px;border:1px solid #e1dfd8}
.panel.strip{min-height:150px;padding:24px 16px 40px}
.panel span{position:absolute;left:12px;bottom:9px;font-size:11px;letter-spacing:.04em;
  text-transform:uppercase;opacity:.55}
.light{background:#fff;color:#1c1b19}
.dark{background:#0f1115;color:#f3f2ee;border-color:#0f1115}
.brand{background:__BRAND__;color:#fff;border-color:transparent}
.panel img{display:block;max-width:100%}
.square>img{height:150px}
.wide>img{max-height:110px;width:min(100%,420px)}
.strip>img.black,.strip>img.white{height:56px;width:auto;max-width:90%}
.black{filter:brightness(0)}
.white{filter:brightness(0) invert(1)}
@media(max-width:820px){.pair{grid-template-columns:1fr}.quad{grid-template-columns:1fr 1fr}}
body.only{padding:16px;background:#ecebe7}
body.only h1,body.only .card:not(.show){display:none}
body.only .card{margin:0 auto}
</style></head><body>
<h1>__TITLE__</h1>
__BODY__
<script>
var m=/only=(\\w+)/.exec(location.hash);
if(m){document.body.classList.add('only');
  document.querySelectorAll('.card').forEach(function(c){if(c.dataset.id===m[1])c.classList.add('show')});}
</script>
</body></html>
"""


def trim_bottom(png):
    """Cut the empty page background below the card (needs Pillow; else no-op)."""
    try:
        from PIL import Image, ImageChops
    except ImportError:
        return
    im = Image.open(str(png)).convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((2, im.size[1] - 2)))
    box = ImageChops.difference(im, bg).getbbox()
    if box:
        im.crop((0, 0, im.size[0], min(im.size[1], box[3] + 16))).save(str(png))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--brand", default="#2F6FF5", help="brand color for the knockout panel")
    ap.add_argument("--name", default="", help="brand name for the page heading")
    ap.add_argument("--lang", default=i18n.lang(), choices=sorted(i18n.data()["languages"]))
    ap.add_argument("--shots", action="store_true", help="also write shots/NN.png per concept")
    a = ap.parse_args()

    project = Path(a.project).resolve()
    if not (project / "concepts").is_dir():
        sys.exit("no concepts/ folder in %s" % project)
    if not re.match(r"^#[0-9a-fA-F]{3,8}$", a.brand):
        sys.exit("--brand must be a hex color like #2F6FF5")
    ids = build(project, a.brand, a.name, a.lang)
    print("wrote %s (%d concepts)" % (project / "preview.html", len(ids)))

    if a.shots:
        shots = project / "shots"
        shots.mkdir(exist_ok=True)
        for old in shots.glob("*.png"):
            old.unlink()
        url = (project / "preview.html").as_uri()
        for i in ids:
            n = len(collect(project / "concepts")[i])
            out = shots / ("%s.png" % i)
            if render.screenshot_html("%s#only=%s" % (url, i), out, 1280, 420 + 330 * n):
                trim_bottom(out)
                print("shot %s" % out)
            else:
                print("could not screenshot (no Chromium-family browser found); "
                      "render single files with export.py instead")
                break


if __name__ == "__main__":
    main()
