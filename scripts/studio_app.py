#!/usr/bin/env python3
"""Logo Studio desktop app: a native window (pywebview) on top of studio.py.

Usage:
  studio_app.py [--root ~/logos]
  studio_app.py --selftest OUTDIR [--steps "#/new|0;#/p/acme|600"]

--selftest opens the real window, visits each step (route|scroll offset), saves
a picture of what the window shows (step-N.png) and a report of what is on the
page (report.json: headings, counts, images that failed to load, script errors),
then closes. This checks the app itself rather than a browser.
"""
import argparse
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import i18n  # noqa: E402
import studio  # noqa: E402

PROBE = """JSON.stringify({
  route: location.hash, heading: (document.querySelector('h1') || {}).innerText || '',
  projects: document.querySelectorAll('#plist a').length,
  concepts: document.querySelectorAll('.sheet').length,
  photo_scenes: document.querySelectorAll('.mock.photo svg').length,
  form_fields: document.querySelectorAll('form.brief input, form.brief textarea').length,
  panels: document.querySelectorAll('.panel').length,
  broken_images: Array.from(document.images).filter(function(i){return !i.complete || !i.naturalWidth}).map(function(i){return i.getAttribute('src')}),
  status_box: ((document.querySelector('#nextbox') || {}).innerText || '').slice(0, 160),
  usage_panel: ((document.querySelector('#use') || {}).innerText || '').replace(/\\s+/g, ' ').slice(0, 220),
  script_errors: window.__errors || []
})"""


def snapshot(window, path):
    """Save what the window's web view is showing, using WebKit's own snapshot."""
    from AppKit import NSBitmapImageRep
    from PyObjCTools import AppHelper
    from webview.platforms.cocoa import BrowserView
    done = threading.Event()

    def take():
        view = BrowserView.instances[window.uid].webview

        def handler(image, error):
            if image is not None:
                rep = NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
                rep.representationUsingType_properties_(4, None).writeToFile_atomically_(str(path), True)  # 4 = PNG
            done.set()
        view.takeSnapshotWithConfiguration_completionHandler_(None, handler)
    AppHelper.callAfter(take)
    done.wait(15)
    return Path(path).exists()


def selftest(window, outdir, steps):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    report = []
    time.sleep(3)
    for n, step in enumerate(steps, 1):
        route, _, scroll = step.partition("|")
        window.evaluate_js("location.hash = %s" % json.dumps(route))
        time.sleep(3.5)
        window.evaluate_js("window.scrollTo(0, %d)" % int(scroll or 0))
        time.sleep(1.5)
        try:
            info = json.loads(window.evaluate_js(PROBE))
        except Exception as e:
            info = {"error": "%s: %s" % (type(e).__name__, e)}
        info["picture"] = "step-%d.png" % n if snapshot(window, outdir / ("step-%d.png" % n)) else None
        report.append(info)
    (outdir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    window.destroy()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(Path.home() / "logos"))
    ap.add_argument("--selftest", metavar="OUTDIR")
    ap.add_argument("--steps", default="#/new|0")
    a = ap.parse_args()
    try:
        import webview
    except ImportError:
        sys.exit("%s\n  python3 %s" % (i18n.t("err.no_pywebview"), Path(__file__).with_name("install_desktop.py")))
    server, url = studio.make_server(a.root, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:   # show "Logo Studio" and our icon rather than Python's in the menu bar and Dock
        from AppKit import NSApplication, NSImage
        from Foundation import NSBundle
        info = NSBundle.mainBundle().localizedInfoDictionary() or NSBundle.mainBundle().infoDictionary()
        info["CFBundleName"] = "Logo Studio"
        icon = Path.home() / "Applications" / "Logo Studio.app" / "Contents" / "Resources" / "icon.icns"
        if icon.exists():
            NSApplication.sharedApplication().setApplicationIconImage_(
                NSImage.alloc().initWithContentsOfFile_(str(icon)))
    except Exception:
        pass
    webview.settings["ALLOW_DOWNLOADS"] = True
    window = webview.create_window("Logo Studio", url, width=1320, height=900, min_size=(940, 620))
    if a.selftest:
        webview.start(selftest, (window, a.selftest, [s for s in a.steps.split(";") if s]))
    else:
        webview.start()
    server.shutdown()


if __name__ == "__main__":
    main()
