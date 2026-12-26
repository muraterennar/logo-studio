#!/usr/bin/env python3
"""Claude Code status line command for Logo Studio.

Claude Code passes session data as JSON on stdin each time it updates the
status line. The plan limits (5-hour and weekly windows) are only available
this way, so this script saves them to a file that Logo Studio reads, and
prints a one-line summary for the terminal.

Configured in ~/.claude/settings.json:
  "statusLine": {"type": "command", "command": "python3 <this file>"}
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import i18n  # noqa: E402

OUT = Path(os.environ.get("LOGO_STUDIO_LIMITS") or
           (Path.home() / "Library" / "Application Support" / "LogoStudio" / "limits.json"))


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    limits = data.get("rate_limits") if isinstance(data.get("rate_limits"), dict) else {}
    ctx = data.get("context_window") if isinstance(data.get("context_window"), dict) else {}
    model = (data.get("model") or {}).get("display_name") or ""

    keep = {}
    try:   # a session that has not replied yet has no limits; keep the last known ones
        keep = json.loads(OUT.read_text(encoding="utf-8")).get("rate_limits") or {}
    except (OSError, ValueError):
        pass
    for key in ("five_hour", "seven_day"):
        if isinstance(limits.get(key), dict) and limits[key].get("used_percentage") is not None:
            keep[key] = {"used_percentage": limits[key]["used_percentage"],
                         "resets_at": limits[key].get("resets_at")}
    record = {"rate_limits": keep, "seen_at": time.time(), "model": model,
              "context_used": ctx.get("used_percentage")}
    try:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        tmp = OUT.with_suffix(".tmp.%d" % os.getpid())
        tmp.write_text(json.dumps(record), encoding="utf-8")
        tmp.replace(OUT)
    except OSError:
        pass

    parts = [model] if model else []
    if ctx.get("used_percentage") is not None:
        parts.append(i18n.t("sl.context", n=round(float(ctx["used_percentage"]))))
    for key, label in (("five_hour", "sl.five"), ("seven_day", "sl.week")):
        if isinstance(limits.get(key), dict) and limits[key].get("used_percentage") is not None:
            parts.append(i18n.t(label, n=round(100 - float(limits[key]["used_percentage"]))))
    print(" | ".join(parts))


if __name__ == "__main__":
    main()
