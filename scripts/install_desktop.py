#!/usr/bin/env python3
"""Install Logo Studio as a macOS desktop app.

Creates a private Python environment with pywebview in
~/Library/Application Support/LogoStudio/venv and a double-clickable
"Logo Studio.app" in ~/Applications. Safe to run again.
"""
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import i18n  # noqa: E402
import render  # noqa: E402

SUPPORT = Path.home() / "Library" / "Application Support" / "LogoStudio"
VENV = SUPPORT / "venv"
APP = Path.home() / "Applications" / "Logo Studio.app"


def main():
    if sys.platform != "darwin":
        sys.exit("This installer is for macOS. Elsewhere: pip install pywebview, then run studio_app.py (a desktop window).")
    SUPPORT.mkdir(parents=True, exist_ok=True)
    py = VENV / "bin" / "python"
    if not py.exists():
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "pywebview", "fonttools"])

    macos, res = APP / "Contents" / "MacOS", APP / "Contents" / "Resources"
    macos.mkdir(parents=True, exist_ok=True)
    res.mkdir(parents=True, exist_ok=True)
    launcher = macos / "LogoStudio"
    launcher.write_text('#!/bin/sh\nexec %s %s "$@"\n' % (shlex.quote(str(py)), shlex.quote(str(HERE / "studio_app.py"))))
    launcher.chmod(0o755)
    with open(APP / "Contents" / "Info.plist", "wb") as f:
        plistlib.dump({"CFBundleName": "Logo Studio", "CFBundleDisplayName": "Logo Studio",
                       "CFBundleIdentifier": "local.logo-studio", "CFBundleExecutable": "LogoStudio",
                       "CFBundleIconFile": "icon", "CFBundlePackageType": "APPL",
                       "CFBundleShortVersionString": "1.0", "NSHighResolutionCapable": True}, f)
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "icon.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            render.render_svg(HERE.parent / "studio" / "icon.svg", iconset / ("icon_%dx%d.png" % (size, size)), size, size)
            render.render_svg(HERE.parent / "studio" / "icon.svg", iconset / ("icon_%dx%d@2x.png" % (size, size)), size * 2, size * 2)
        if shutil.which("iconutil"):
            subprocess.call(["iconutil", "-c", "icns", str(iconset), "-o", str(res / "icon.icns")])
    subprocess.call(["touch", str(APP)])
    print(i18n.t("app.installed", p=APP))


if __name__ == "__main__":
    main()
