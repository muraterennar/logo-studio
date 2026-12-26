"""Token usage read from Claude Code's local session transcripts, plus the plan
limits captured by the status line hook (statusline.py), for Logo Studio.

Transcripts live in ~/.claude/projects/<project>/**/*.jsonl. Every assistant
message carries a `usage` object. A "turn" is everything Claude did between
two prompts typed by the user. A turn counts towards a logo project when one
of its tool calls touched logos/<slug>.
"""
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

TRANSCRIPTS = Path.home() / ".claude" / "projects"
LIMITS_FILE = Path(os.environ.get("LOGO_STUDIO_LIMITS") or
                   (Path.home() / "Library" / "Application Support" / "LogoStudio" / "limits.json"))
WINDOW_DAYS = 30
SLUG_IN_PATH = re.compile(r"(?<![A-Za-z0-9_-])logos/([a-z0-9][a-z0-9-]{0,60})")
KEYS = (("input_tokens", "input"), ("cache_creation_input_tokens", "cache_write"),
        ("cache_read_input_tokens", "cache_read"), ("output_tokens", "output"))
_cache = {}


def _ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def _new_turn(o):
    return {"start": _ts(o.get("timestamp")), "end": 0.0, "slugs": set(), "msgs": {}}


def _read_more(path, state):
    """Parse the lines appended to a transcript since the last call.
    state = {"offset", "turns", "cur"}; transcripts are append-only."""
    try:
        handle = open(path, "rb")
    except OSError:
        return
    with handle:
        handle.seek(state["offset"])
        for raw in handle:
            if not raw.endswith(b"\n"):
                break                      # a line still being written; pick it up next time
            state["offset"] += len(raw)
            if b'"type":"user"' not in raw and b'"type":"assistant"' not in raw:
                continue
            try:
                o = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            kind, cur = o.get("type"), state["cur"]
            if kind == "user":
                typed = isinstance(o.get("origin"), dict) and o["origin"].get("kind") == "human"
                if typed or cur is None:
                    state["cur"] = _new_turn(o)
                    state["turns"].append(state["cur"])
            elif kind == "assistant":
                msg = o.get("message") or {}
                usage = msg.get("usage")
                if not isinstance(usage, dict):
                    continue
                if cur is None:
                    cur = state["cur"] = _new_turn(o)
                    state["turns"].append(cur)
                # One message is written as several lines (one per content block);
                # keying by id keeps its usage from being counted more than once.
                cur["msgs"][msg.get("id") or o.get("uuid")] = {
                    name: int(usage.get(src) or 0) for src, name in KEYS}
                cur["end"] = max(cur["end"], _ts(o.get("timestamp")))
                if b'"tool_use"' in raw:
                    cur["slugs"].update(SLUG_IN_PATH.findall(raw.decode("utf-8", "replace")))


def _turns():
    cutoff = time.time() - WINDOW_DAYS * 86400
    seen, result = set(), []
    if not TRANSCRIPTS.is_dir():
        return result
    for path in TRANSCRIPTS.rglob("*.jsonl"):
        try:
            st = path.stat()
        except OSError:
            continue
        if st.st_mtime < cutoff:
            continue
        key = str(path)
        seen.add(key)
        state = _cache.get(key)
        if state is None or st.st_size < state["offset"]:
            state = _cache[key] = {"offset": 0, "turns": [], "cur": None}
        if st.st_size > state["offset"]:
            _read_more(path, state)
        for t in state["turns"]:
            if t["msgs"]:
                tok = {name: 0 for _, name in KEYS}
                for m in t["msgs"].values():
                    for name in tok:
                        tok[name] += m[name]
                result.append({"start": t["start"], "end": t["end"] or t["start"],
                               "slugs": t["slugs"], "tokens": tok})
    for key in [k for k in _cache if k not in seen]:
        del _cache[key]
    return result


def _add(total, tok):
    for k, v in tok.items():
        total[k] = total.get(k, 0) + v
    total["total"] = sum(total.get(name, 0) for _, name in KEYS)


def _limits():
    """What statusline.py last saw. Claude Code only hands these numbers to a
    status line command, so they are as fresh as the last time Claude replied."""
    try:
        data = json.loads(LIMITS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    windows = []
    for key in ("five_hour", "seven_day"):
        w = (data.get("rate_limits") or {}).get(key)
        if isinstance(w, dict) and w.get("used_percentage") is not None:
            resets = w.get("resets_at")
            if isinstance(resets, str):
                resets = _ts(resets)
            used = float(w["used_percentage"])
            if resets and float(resets) < time.time():
                used = 0.0   # the window has rolled over since the last reading
            windows.append({"key": key, "used": round(used, 1),
                            "left": round(max(0.0, 100.0 - used), 1), "resets_at": resets})
    return {"windows": windows, "seen_at": data.get("seen_at"), "model": data.get("model"),
            "context_used": data.get("context_used")}


def summary(slug=None):
    turns = _turns()
    midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    today, project, last = {"turns": 0}, {"turns": 0}, None
    for t in turns:
        if t["end"] >= midnight:
            _add(today, t["tokens"])
            today["turns"] += 1
        if slug and slug in t["slugs"]:
            _add(project, t["tokens"])
            project["turns"] += 1
            if last is None or t["end"] > last["end"]:
                last = t
    out = {"today": today, "limits": _limits(), "limits_file": str(LIMITS_FILE),
           "generated": time.time()}
    if slug:
        out["project"] = project
        if last:
            tok = dict(last["tokens"])
            tok["total"] = sum(tok.values())
            out["last_turn"] = {"tokens": tok, "at": last["end"]}
    return out


if __name__ == "__main__":
    import sys
    print(json.dumps(summary(sys.argv[1] if len(sys.argv) > 1 else None), indent=2, ensure_ascii=False))
