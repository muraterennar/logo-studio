#!/usr/bin/env python3
"""Install Logo Studio as a desktop app. Safe to run again.

Creates a private Python environment (pywebview, fontTools) in the app's data
folder, then:
  macOS    "Logo Studio.app" in ~/Applications, with the app icon
  Windows  a "Logo Studio" shortcut on the Desktop and in the Start menu, with the app icon
  Linux    a launcher entry in ~/.local/share/applications
"""
import os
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
import paths  # noqa: E402
import render  # noqa: E402

APP_SCRIPT = HERE / "studio_app.py"


def version():
    try:
        return (HERE.parent / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0"


def make_environment():
    venv = paths.data_dir() / "venv"
    py = paths.app_python()
    if not py.exists():
        paths.data_dir().mkdir(parents=True, exist_ok=True)
        subprocess.check_call([sys.executable, "-m", "venv", str(venv)])
    subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    subprocess.check_call([str(py), "-m", "pip", "install", "--quiet", "pywebview", "fonttools"])
    return py


def install_mac(py):
    app = Path.home() / "Applications" / "Logo Studio.app"
    macos, res = app / "Contents" / "MacOS", app / "Contents" / "Resources"
    macos.mkdir(parents=True, exist_ok=True)
    res.mkdir(parents=True, exist_ok=True)
    # macOS shows an app under the icon and name of the bundle its process runs from. Starting
    # the environment's `python` would hand the process over to Python's own bundle (its rocket
    # icon in the Dock, Mission Control and the app switcher). So the interpreter is linked into
    # this bundle and started from here, with the environment's packages on its path.
    real, packages = subprocess.check_output([str(py), "-c", (
        "import os, sys, sysconfig;"
        "app = os.path.join(sys.base_prefix, 'Resources', 'Python.app', 'Contents', 'MacOS', 'Python');"
        "print(app if os.path.exists(app) else os.path.realpath(sys.executable));"
        "print(sysconfig.get_paths()['purelib'])")]).decode().split("\n")[:2]
    linked = macos / "python"
    if linked.is_symlink() or linked.exists():
        linked.unlink()
    linked.symlink_to(real)
    launcher = macos / "LogoStudio"
    launcher.write_text("#!/bin/sh\nPYTHONPATH=%s exec %s %s \"$@\"\n"
                        % (shlex.quote(packages), shlex.quote(str(linked)), shlex.quote(str(APP_SCRIPT))))
    launcher.chmod(0o755)
    with open(app / "Contents" / "Info.plist", "wb") as f:
        plistlib.dump({"CFBundleName": "Logo Studio", "CFBundleDisplayName": "Logo Studio",
                       "CFBundleIdentifier": "local.logo-studio", "CFBundleExecutable": "LogoStudio",
                       "CFBundleIconFile": "icon", "CFBundlePackageType": "APPL",
                       "CFBundleShortVersionString": version(), "NSHighResolutionCapable": True}, f)
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "icon.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            render.render_svg(paths.ICON_SVG, iconset / ("icon_%dx%d.png" % (size, size)), size, size)
            render.render_svg(paths.ICON_SVG, iconset / ("icon_%dx%d@2x.png" % (size, size)), size * 2, size * 2)
        if shutil.which("iconutil"):
            subprocess.call(["iconutil", "-c", "icns", str(iconset), "-o", str(res / "icon.icns")])
            shutil.copyfile(str(res / "icon.icns"), str(paths.ICON_ICNS))   # the running app reads this one
    subprocess.call(["touch", str(app)])
    register = ("/System/Library/Frameworks/CoreServices.framework/Frameworks/"
                "LaunchServices.framework/Support/lsregister")
    if os.path.exists(register):          # make Finder and the Dock pick up the new icon
        subprocess.call([register, "-f", str(app)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return app


def install_windows(py):
    pyw = py.with_name("pythonw.exe")     # no console window
    target = pyw if pyw.exists() else py
    # The values travel as environment variables, so no path is ever pasted into the command text.
    script = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LS_LINK);"
              "$s.TargetPath=$env:LS_TARGET;$s.Arguments=[char]34+$env:LS_SCRIPT+[char]34;"
              "$s.WorkingDirectory=$env:LS_DIR;$s.IconLocation=$env:LS_ICON;"
              "$s.Description='Logo Studio';$s.Save()")
    made = []
    for folder in (Path.home() / "Desktop",
                   Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs"):
        if not folder.is_dir():
            continue
        link = folder / "Logo Studio.lnk"
        env = dict(os.environ, LS_LINK=str(link), LS_TARGET=str(target), LS_SCRIPT=str(APP_SCRIPT),
                   LS_DIR=str(HERE.parent), LS_ICON=str(paths.ICON_ICO))
        if subprocess.call(["powershell", "-NoProfile", "-Command", script], env=env) == 0:
            made.append(link)
    return made[0] if made else target


def install_linux(py):
    entry = Path.home() / ".local" / "share" / "applications" / "logo-studio.desktop"
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("[Desktop Entry]\nType=Application\nName=Logo Studio\nExec=%s %s\nIcon=%s\n"
                     "Terminal=false\nCategories=Graphics;\n"
                     % (shlex.quote(str(py)), shlex.quote(str(APP_SCRIPT)), paths.ICON_PNG))
    return entry


def main():
    py = make_environment()
    where = {"darwin": install_mac, "win32": install_windows}.get(sys.platform, install_linux)(py)
    print(i18n.t("app.installed", p=where))


if __name__ == "__main__":
    main()
