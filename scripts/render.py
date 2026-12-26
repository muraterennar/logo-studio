"""Shared SVG/HTML -> PNG rendering for the logo skill.

No Python dependencies. Uses whichever renderer the machine already has:
rsvg-convert, resvg, the cairosvg module, or a Chromium-family browser run
headless. Import from the sibling scripts; not meant to be run directly.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")
CHROME_APPS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
CHROME_BINS = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
               "brave-browser", "microsoft-edge", "chrome"]


def find_chrome():
    for p in CHROME_APPS:
        if os.path.exists(p):
            return p
    for b in CHROME_BINS:
        p = shutil.which(b)
        if p:
            return p
    return None


def svg_size(svg_path):
    """(width, height) of the SVG's viewBox, falling back to width/height attrs."""
    head = Path(svg_path).read_text(encoding="utf-8", errors="replace")[:4000]
    m = re.search(r'viewBox\s*=\s*["\']\s*([-\d.eE]+)[\s,]+([-\d.eE]+)[\s,]+([-\d.eE]+)[\s,]+([-\d.eE]+)', head)
    size = None
    if m:
        size = float(m.group(3)), float(m.group(4))
    else:
        w = re.search(r'<svg[^>]*\swidth\s*=\s*["\']([\d.]+)', head)
        h = re.search(r'<svg[^>]*\sheight\s*=\s*["\']([\d.]+)', head)
        if w and h:
            size = float(w.group(1)), float(h.group(1))
    if not size or size[0] <= 0 or size[1] <= 0:
        raise ValueError("%s needs a viewBox with a positive width and height" % svg_path)
    return size


def png_size(png_path):
    with open(png_path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("%s is not a PNG" % png_path)
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def _run(cmd, timeout=90):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def screenshot_html(url, out_png, width, height, chrome=None, wait_ms=0):
    """Screenshot a page (file:// or http URL) at width x height, transparent
    where the page paints nothing. Returns True on success."""
    chrome = chrome or find_chrome()
    if not chrome:
        return False
    out_png = str(Path(out_png).resolve())
    # A throwaway profile keeps this from touching the user's running browser.
    with tempfile.TemporaryDirectory(prefix="logo-chrome-") as profile:
        cmd = [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
               "--no-first-run", "--no-default-browser-check",
               "--user-data-dir=" + profile,
               "--force-device-scale-factor=1",
               "--default-background-color=00000000",
               "--window-size=%d,%d" % (width, height),
               "--screenshot=" + out_png]
        if wait_ms:      # let the page finish its own requests first
            cmd.append("--virtual-time-budget=%d" % wait_ms)
        cmd.append(url)
        try:
            _run(cmd)
        except (subprocess.TimeoutExpired, OSError):
            return False
    return os.path.exists(out_png)


def _chrome_svg(svg, out_png, w, h, bg):
    # Browsers refuse very small windows, so tiny sizes are drawn in the corner
    # of a larger window and cropped afterwards.
    win_w, win_h = max(w, 600), max(h, 400)
    with tempfile.TemporaryDirectory(prefix="logo-wrap-") as tmp:
        page = Path(tmp) / "wrap.html"
        page.write_text(
            '<!doctype html><html><body style="margin:0;background:transparent">'
            '<div style="width:%dpx;height:%dpx;background:%s">'
            '<img src="%s" style="display:block;width:%dpx;height:%dpx"></div></body></html>'
            % (w, h, bg or "transparent", Path(svg).resolve().as_uri(), w, h),
            encoding="utf-8")
        raw = Path(tmp) / "raw.png"
        if not screenshot_html(page.as_uri(), raw, win_w, win_h):
            return False
        if png_size(raw) == (w, h):
            shutil.copyfile(str(raw), str(out_png))
            return True
        return _crop_top_left(raw, out_png, w, h)


def _crop_top_left(src, dst, w, h):
    try:
        from PIL import Image
        Image.open(str(src)).crop((0, 0, w, h)).save(str(dst))
        return True
    except ImportError:
        pass
    if shutil.which("sips"):
        sw, sh = png_size(src)
        # sips crops around the centre; the offset moves the window to the corner.
        r = _run(["sips", "-c", str(h), str(w), "--cropOffset", "0", "0",
                  str(src), "--out", str(dst)])
        return r.returncode == 0 and os.path.exists(str(dst)) and png_size(dst) == (w, h)
    return False


def render_svg(svg, out_png, width, height=None, bg=None):
    """Render svg to a PNG of exactly width x height (height defaults to the
    SVG's aspect ratio). bg=None keeps transparency; otherwise a CSS color.
    Returns the name of the renderer used; raises RuntimeError if none work."""
    svg, out_png = str(svg), str(out_png)
    if bg is not None and not COLOR_RE.match(str(bg)):
        raise ValueError("background must be a hex color like #ffffff, not %r" % (bg,))
    if height is None:
        vw, vh = svg_size(svg)
        height = max(1, round(width * vh / vw))
    width, height = int(width), int(height)
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)

    if shutil.which("rsvg-convert"):
        cmd = ["rsvg-convert", "-w", str(width), "-h", str(height)]
        if bg:
            cmd += ["-b", bg]
        if _run(cmd + [svg, "-o", out_png]).returncode == 0:
            return "rsvg-convert"
    if shutil.which("resvg"):
        cmd = ["resvg", "-w", str(width), "-h", str(height)]
        if bg:
            cmd += ["--background", bg]
        if _run(cmd + [svg, out_png]).returncode == 0:
            return "resvg"
    try:
        import cairosvg
        cairosvg.svg2png(url=svg, write_to=out_png, output_width=width,
                         output_height=height, background_color=bg)
        return "cairosvg"
    except ImportError:
        pass
    except Exception as e:  # cairosvg chokes on some valid SVG; try the browser
        sys.stderr.write("cairosvg failed (%s); trying a browser\n" % e)
    if _chrome_svg(svg, out_png, width, height, bg):
        return "chrome"
    raise RuntimeError(
        "No SVG renderer found. Install one of: Google Chrome (or Chromium/Brave/Edge), "
        "librsvg (`brew install librsvg`), resvg, or `pip install cairosvg`.")
