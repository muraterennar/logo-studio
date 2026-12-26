"""Every user-facing text of Logo Studio comes from one file: studio/lang.json.
This module reads it, remembers the chosen language, and formats messages.

lang.json: {"default": "en", "languages": {"en": "English", ...},
            "strings": {"en": {"key": "text with {placeholders}"}, "tr": {...}, ...}}
To add a language, add it under "languages" and give it a block under "strings";
keys missing from a block fall back to the default language.
"""
import json
from pathlib import Path

LANG_FILE = Path(__file__).resolve().parent.parent / "studio" / "lang.json"
SETTINGS_FILE = Path.home() / "Library" / "Application Support" / "LogoStudio" / "settings.json"
# Who does the drawing: "mcp" = any AI app connected over MCP (nothing is started from here),
# "claude" = Claude Code started by the app, "custom" = another command-line agent.
ENGINES = ("mcp", "claude", "custom")
ENGLISH_NAME = {"en": "English", "tr": "Turkish", "de": "German"}   # for instructions given to Claude
_cache = {"mtime": None, "data": None}


def data():
    try:
        mtime = LANG_FILE.stat().st_mtime
        if _cache["mtime"] != mtime:
            _cache.update(mtime=mtime, data=json.loads(LANG_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        if _cache["data"] is None:
            _cache["data"] = {"default": "en", "languages": {"en": "English"}, "strings": {"en": {}}}
    return _cache["data"]


def settings():
    d = data()
    out = {"lang": d.get("default", "en"), "model": "", "engine": "", "command": ""}
    try:
        saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        if saved.get("lang") in d["languages"]:
            out["lang"] = saved["lang"]
        out["model"] = str(saved.get("model") or "")
        if saved.get("engine") in ENGINES:
            out["engine"] = saved["engine"]
        out["command"] = str(saved.get("command") or "")
    except (OSError, ValueError):
        pass
    return out


def save_settings(**changes):
    cur = settings()
    if changes.get("lang") in data()["languages"]:
        cur["lang"] = changes["lang"]
    if "model" in changes:
        cur["model"] = str(changes["model"] or "")[:20]
    if changes.get("engine") in ENGINES:
        cur["engine"] = changes["engine"]
    if "command" in changes:
        cur["command"] = str(changes["command"] or "")[:500]
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(cur), encoding="utf-8")
    return cur


def lang():
    return settings()["lang"]


def strings(code=None):
    """All strings for a language, with the default language filling any gaps."""
    d = data()
    merged = dict(d["strings"].get(d.get("default", "en"), {}))
    merged.update(d["strings"].get(code or lang(), {}))
    return merged


def t(key, code=None, **values):
    text = strings(code).get(key, key)
    for name, value in values.items():
        text = text.replace("{%s}" % name, str(value))
    return text


def language_name(code=None):
    return ENGLISH_NAME.get(code or lang(), "English")
