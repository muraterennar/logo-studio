"""Where Logo Studio keeps its own data, on each operating system.

Projects live in ~/logos everywhere. Settings, the AI-listener heartbeats, the
Claude Code limits file and the app's private Python environment live in the
platform's usual place for application data.
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def data_dir():
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "LogoStudio"
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")) / "LogoStudio"
    return Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "logo-studio"


def app_python():
    """The Python of the environment the installer creates (it has pywebview and fontTools)."""
    venv = data_dir() / "venv"
    return venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def trash_dir(projects_root):
    """Where a deleted project goes, so that deleting is never final: the user's Trash on macOS,
    otherwise a hidden .trash folder next to the projects."""
    if os.environ.get("LOGO_STUDIO_TRASH"):
        return Path(os.environ["LOGO_STUDIO_TRASH"])
    if sys.platform == "darwin":
        return Path.home() / ".Trash"
    return Path(projects_root) / ".trash"


ICON_SVG = REPO / "studio" / "icon.svg"     # the app icon: the mark on its tile
ICON_PNG = REPO / "studio" / "icon.png"     # same, 512 px (Linux windows, fallbacks)
ICON_ICO = REPO / "studio" / "icon.ico"     # same, for Windows windows and shortcuts
ICON_ICNS = data_dir() / "icon.icns"        # built on macOS by the installer
