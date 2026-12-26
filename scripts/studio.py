#!/usr/bin/env python3
"""Backend of the Logo Studio desktop app (see studio_app.py).

The window's page talks to this over a private local connection: it listens on
127.0.0.1 on a random port and only answers the window that was handed the
launch key, so it cannot be opened from a browser. It saves the brief to
<root>/<slug>/brief.json, lists the SVGs Claude writes to <root>/<slug>/concepts/,
saves the user's picks and notes to feedback.json, and can start an agent (runner.py).
Every text it shows comes from studio/lang.json through i18n.py.
Standard library only. Not meant to be run on its own.
"""
import hmac
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import preview  # noqa: E402  (file naming rules and <title>/<desc> reading)
import i18n  # noqa: E402
import paths  # noqa: E402
import usage  # noqa: E402
import runner  # noqa: E402

PAGE = HERE.parent / "studio" / "window.html"   # the window's interface, never served to a browser
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
TEXT_FIELDS = {"name": 80, "tagline": 120, "about": 1200, "primary": 9, "secondary": 9,
               "color_mode": 10, "font_mood": 30, "letter_case": 20, "detail": 20,
               "symbol_idea": 400, "avoid": 400, "notes": 1200}
LIST_FIELDS = ("types", "styles", "feelings")
ROOT = Path.home() / "logos"
ALLOWED_HOSTS = set()
KEY = secrets.token_urlsafe(24)     # handed to the app window only


def slugify(name):
    # Strip accents in any language (ç -> c, ü -> u, é -> e); a few letters have no accent form.
    plain = unicodedata.normalize("NFKD", name.replace("ı", "i").replace("ß", "ss").replace("ø", "o"))
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
    return s[:60].strip("-") or "logo"


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def mtime(path):
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


LISTENERS = paths.data_dir() / "listeners"


def listeners():
    """AI apps that are waiting in logo_wait_for_work right now (they refresh a small file)."""
    out = []
    if LISTENERS.is_dir():
        for f in LISTENERS.glob("*.json"):
            info = read_json(f, {})
            age = time.time() - float(info.get("at") or 0)
            if age < 20:
                out.append({"client": str(info.get("client") or "AI"), "at": info.get("at")})
            elif age > 3600:
                try:
                    f.unlink()
                except OSError:
                    pass
    return out


def request_of(project):
    """The "do this now" note the app leaves for a connected AI, while the work is still pending."""
    req = live_request(project)
    if not req:
        return None
    return {"state": "picked" if req.get("picked_at") else "sent", "at": req.get("at"),
            "client": req.get("client") or ""}


def live_request(project):
    """The request file's content if it still applies, else None (and the file is removed).
    It stops applying when the work it asked for is done, when the user has since changed the
    brief or the feedback, or when an AI picked it up long ago and never delivered."""
    path = project / ".request.json"
    req = read_json(path, None)
    if not req:
        return None
    at = float(req.get("at") or 0)
    stale = (state_of(project) not in ("brief", "waiting")
             or at < max(mtime(project / "brief.json"), mtime(project / "feedback.json")) - 1
             or (req.get("picked_at") and time.time() - float(req["picked_at"]) > 20 * 60))
    if stale:
        try:
            path.unlink()
        except OSError:
            pass
        return None
    return req


def trash_project(project):
    """Move a project folder to the Trash and return where it went. Nothing is erased."""
    project = Path(project)
    if project.is_symlink() or project.resolve().parent != ROOT.resolve():
        raise ValueError("not a project folder")
    bin_dir = paths.trash_dir(ROOT)
    bin_dir.mkdir(parents=True, exist_ok=True)
    target = bin_dir / ("logo-studio-%s" % project.name)
    if target.exists():                      # an earlier project of the same name is already there
        target = bin_dir / ("logo-studio-%s-%s" % (project.name, time.strftime("%Y%m%d-%H%M%S")))
    shutil.move(str(project), str(target))
    return target


def concept_files(project):
    d = project / "concepts"
    return sorted(d.glob("*.svg")) if d.is_dir() else []


def final_files(project):
    d = project / "final"
    return sorted(f for f in d.iterdir() if f.is_file() and not f.name.startswith(".")) if d.is_dir() else []


def state_of(project):
    """Where the project is in the brief -> concepts -> feedback -> final loop."""
    concepts = concept_files(project)
    newest = max([mtime(f) for f in concepts] or [0.0])
    fb = mtime(project / "feedback.json")
    finals = final_files(project)
    if finals and max(mtime(f) for f in finals) >= max(fb, newest, mtime(project / "brief.json")):
        return "final"
    if not concepts:
        return "brief"
    if fb > newest or mtime(project / "brief.json") > newest:
        return "waiting"
    return "concepts"


def summary(project):
    brief = read_json(project / "brief.json", {})
    files = concept_files(project)
    icons = [f for f in files if "-icon" in f.name and "-ondark" not in f.name] or files
    job = runner.get(project.name)
    return {"slug": project.name, "name": brief.get("name") or project.name,
            "state": "running" if job and job["state"] == "running" else state_of(project),
            "thumb": ("concepts/%s?v=%d" % (icons[0].name, mtime(icons[0]))) if icons else None,
            "updated": max([mtime(project / "brief.json")] + [mtime(f) for f in files])}


def detail(project):
    concepts = []
    groups = preview.collect(project / "concepts") if (project / "concepts").is_dir() else {}
    for num in sorted(groups):
        variants, title, desc = {}, "", ""
        order = [k for k in preview.ORDER if k in groups[num]] + \
            sorted(k for k in groups[num] if k not in preview.ORDER)
        for k in order:
            v = groups[num][k]
            if "base" not in v:
                continue
            title = title or preview.meta(v["base"], "title")
            desc = desc or preview.meta(v["base"], "desc")
            try:
                w, h = preview.render.svg_size(v["base"])
            except (ValueError, ZeroDivisionError):
                w, h = 1.0, 1.0
            dark = v.get("dark", v["base"])
            variants[k] = {"base": "concepts/%s?v=%d" % (v["base"].name, mtime(v["base"])),
                           "dark": "concepts/%s?v=%d" % (dark.name, mtime(dark)),
                           "ratio": round(w / h, 3)}
        if variants:
            concepts.append({"id": num, "title": title, "desc": desc, "variants": variants})
    finals = [{"name": f.name, "size": f.stat().st_size,
               "url": "final/%s?v=%d" % (f.name, mtime(f))} for f in final_files(project)]
    stamps = [mtime(project / n) for n in ("brief.json", "feedback.json")]
    stamps += [mtime(f) for f in concept_files(project) + final_files(project)]
    return {"slug": project.name, "path": str(project), "state": state_of(project),
            "brief": read_json(project / "brief.json", {}),
            "feedback": read_json(project / "feedback.json", {}),
            "concepts": concepts, "final": finals, "job": runner.get(project.name),
            "request": request_of(project), "listeners": listeners(),
            "version": "%d-%d" % (int(max(stamps or [0]) * 1000), len(stamps))}


def clean_brief(body):
    brief = {}
    for key, limit in TEXT_FIELDS.items():
        brief[key] = str(body.get(key) or "").strip()[:limit]
    for key in LIST_FIELDS:
        val = body.get(key)
        brief[key] = [str(x)[:40] for x in val][:8] if isinstance(val, list) else []
    try:
        brief["concepts"] = min(6, max(2, int(body.get("concepts") or 4)))
    except (TypeError, ValueError):
        brief["concepts"] = 4
    for key in ("primary", "secondary"):
        if brief[key] and not re.match(r"^#[0-9a-fA-F]{6}$", brief[key]):
            brief[key] = ""
    return brief


class Handler(BaseHTTPRequestHandler):
    server_version = "LogoStudio/1"

    def log_message(self, *args):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
        headers.update(extra or {})
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def fail(self, code, message):
        self.send(code, {"error": message})

    def guard(self):
        # Only the app window may talk to us: right host name, and the launch key.
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            self.fail(403, "bad host")
            return False
        url = urlparse(self.path)
        cookie = self.headers.get("Cookie") or ""
        for part in cookie.split(";"):
            if hmac.compare_digest(part.strip().encode(), ("sk=" + KEY).encode()):
                return True
        if url.path == "/" and hmac.compare_digest(url.query.encode(), ("k=" + KEY).encode()):
            return True                                      # the window's first request
        self.fail(403, i18n.t("err.window_only"))
        return False

    def project(self, slug):
        if not SLUG_RE.match(slug or ""):
            return None
        p = ROOT / slug
        return p if p.is_dir() else None

    def do_GET(self):
        if not self.guard():
            return
        parts = [unquote(x) for x in urlparse(self.path).path.split("/") if x]
        if not parts:
            return self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8",
                             {"Set-Cookie": "sk=%s; Path=/; HttpOnly; SameSite=Strict" % KEY})
        if parts == ["api", "projects"]:
            items = [summary(p) for p in ROOT.iterdir()
                     if p.is_dir() and SLUG_RE.match(p.name) and (p / "brief.json").exists()] \
                if ROOT.is_dir() else []
            items.sort(key=lambda x: -x["updated"])
            return self.send(200, {"root": str(ROOT), "projects": items})
        if len(parts) == 3 and parts[:2] == ["api", "projects"]:
            p = self.project(parts[2])
            return self.send(200, detail(p)) if p else self.fail(404, "no such project")
        if parts == ["api", "boot"]:
            return self.send(200, boot())
        if parts == ["api", "mcp"]:
            return self.send(200, mcp_info())
        if parts[:2] == ["api", "usage"] and len(parts) <= 3:
            slug = parts[2] if len(parts) == 3 and SLUG_RE.match(parts[2]) else None
            return self.send(200, usage_for(slug))
        if len(parts) == 2 and parts[0] == "mockups" and re.match(r"^[a-z0-9-]+\.(jpg|png)$", parts[1]):
            photo = PAGE.parent / "mockups" / parts[1]
            if not photo.is_file():
                return self.fail(404, "no such file")
            return self.send(200, photo.read_bytes(), mimetypes.guess_type(photo.name)[0] or "image/jpeg",
                             {"Cache-Control": "max-age=86400"})
        if len(parts) >= 3 and parts[0] == "files":
            p = self.project(parts[1])
            if not p:
                return self.fail(404, "no such project")
            target = (p / "/".join(parts[2:])).resolve()
            if p.resolve() not in target.parents or not target.is_file():
                return self.fail(404, "no such file")
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            return self.send(200, target.read_bytes(), ctype,
                             {"Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'"})
        self.fail(404, "not found")

    def do_POST(self):
        if not self.guard():
            return
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.fail(415, "json only")
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > 200000:
            return self.fail(413, "body too large")
        try:
            body = json.loads(self.rfile.read(length))
            assert isinstance(body, dict)
        except Exception:
            return self.fail(400, "bad json")
        parts = [unquote(x) for x in urlparse(self.path).path.split("/") if x]
        now = time.strftime("%Y-%m-%dT%H:%M:%S")

        if parts == ["api", "settings"]:
            i18n.save_settings(**{k: body[k] for k in ("lang", "model", "engine", "command") if k in body})
            return self.send(200, boot())
        if parts == ["api", "mcp", "test"]:
            return self.send(200, mcp_info(fresh=True))
        if parts == ["api", "mcp", "connect"]:
            try:
                mcp_connect()
            except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
                return self.fail(500, str(e))
            return self.send(200, mcp_info())
        if parts == ["api", "projects"]:
            brief = clean_brief(body)
            if not brief["name"]:
                return self.fail(400, i18n.t("err.name_required"))
            slug = str(body.get("slug") or "")
            if slug:
                if not self.project(slug):
                    return self.fail(404, "no such project")
            else:
                base = slug = slugify(brief["name"])
                n = 2
                while (ROOT / slug).exists():
                    slug = "%s-%d" % (base[:56], n)
                    n += 1
            old = read_json(ROOT / slug / "brief.json", {})
            brief.update(slug=slug, created=old.get("created", now), updated=now)
            write_json(ROOT / slug / "brief.json", brief)
            return self.send(200, {"slug": slug})

        if len(parts) == 4 and parts[:2] == ["api", "projects"]:
            p = self.project(parts[2])
            if not p:
                return self.fail(404, "no such project")
            if parts[3] == "feedback":
                notes = body.get("notes") if isinstance(body.get("notes"), dict) else {}
                fb = {"action": "finalize" if body.get("action") == "finalize" else "refine",
                      "favorite": str(body.get("favorite") or "")[:8],
                      "notes": {str(k)[:8]: str(v)[:1200] for k, v in notes.items() if str(v).strip()},
                      "general": str(body.get("general") or "")[:2000], "updated": now}
                write_json(p / "feedback.json", fb)
                return self.send(200, {"ok": True})
            if parts[3] == "delete":
                job = runner.get(p.name)
                if job and job["state"] == "running":
                    return self.fail(409, i18n.t("err.delete_running"))
                try:
                    where = trash_project(p)
                except (OSError, ValueError) as e:
                    return self.fail(500, str(e))
                return self.send(200, {"ok": True, "where": str(where)})
            if parts[3] == "run" and runner.engine() == "mcp":
                write_json(p / ".request.json", {"at": time.time()})    # a listening AI app picks this up
                return self.send(200, {"requested": True})
            if parts[3] == "cancel" and runner.engine() == "mcp":
                try:
                    (p / ".request.json").unlink()
                except OSError:
                    pass
                return self.send(200, {"ok": True})
            if parts[3] == "run":
                try:
                    if "model" in body:
                        i18n.save_settings(model=body.get("model"))
                    return self.send(200, runner.start(p, p.name, i18n.settings()["model"]))
                except runner.RunError as e:
                    return self.fail(409, e.text())
            if parts[3] == "cancel":
                return self.send(200, {"ok": runner.cancel(p.name)})
            if parts[3] == "reveal":
                opener = {"darwin": ["open"], "win32": ["explorer"]}.get(sys.platform, ["xdg-open"])
                subprocess.Popen(opener + [str(p)])
                return self.send(200, {"ok": True})
        self.fail(404, "not found")


MCP_NAME = "logo-studio"
MCP_SERVER = HERE / "mcp_server.py"
_mcp_tools = {"at": 0.0, "tools": [], "error": ""}


def client_python():
    """The Python an AI app should start the MCP server with: one that is always there."""
    if sys.platform == "win32":
        return str(paths.app_python()) if paths.app_python().exists() else sys.executable
    return "/usr/bin/python3" if Path("/usr/bin/python3").exists() else "python3"


def mcp_probe():
    """Start the MCP server the way a client would and ask it for its tools."""
    py = client_python()
    reqs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                        "clientInfo": {"name": "logo-studio-check", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    try:
        r = subprocess.run([py, str(MCP_SERVER)], input="".join(json.dumps(q) + "\n" for q in reqs).encode(),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        replies = [json.loads(l) for l in r.stdout.decode("utf-8", "replace").splitlines() if l.strip()]
        tools = next(x["result"]["tools"] for x in replies if x.get("id") == 2)
        _mcp_tools.update(at=time.time(), error="",
                          tools=[{"name": t["name"], "description": t["description"]} for t in tools])
    except Exception as e:
        _mcp_tools.update(at=time.time(), tools=[], error="%s: %s" % (type(e).__name__, e))
    return _mcp_tools


def boot():
    """What the window needs before it can draw anything: language, texts, settings."""
    s = i18n.settings()
    return {"lang": s["lang"], "languages": i18n.data()["languages"], "strings": i18n.strings(s["lang"]),
            "model": s["model"], "engine": runner.engine(), "command": s["command"],
            "claude_found": bool(runner.find_claude())}


def mcp_info(fresh=False):
    py = client_python()
    registered = False
    try:
        cfg = json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8"))
        registered = MCP_NAME in (cfg.get("mcpServers") or {})
    except (OSError, ValueError):
        pass
    probe = mcp_probe() if fresh or not _mcp_tools["at"] else _mcp_tools
    snippet = {"mcpServers": {MCP_NAME: {"command": py, "args": [str(MCP_SERVER)]}}}
    return {"name": MCP_NAME, "registered": registered, "server": str(MCP_SERVER),
            "add_command": "claude mcp add --scope user %s -- %s %s" % (MCP_NAME, py, MCP_SERVER),
            "remove_command": "claude mcp remove %s -s user" % MCP_NAME,
            "config": json.dumps(snippet, indent=2),
            "codex": "[mcp_servers.%s]\ncommand = %s\nargs = [%s]" % (MCP_NAME, json.dumps(py), json.dumps(str(MCP_SERVER))),
            "desktop_config": str((Path(os.environ.get("APPDATA", "")) / "Claude" if sys.platform == "win32" else
                                   Path.home() / "Library/Application Support/Claude") / "claude_desktop_config.json"),
            "tools": probe["tools"], "error": probe["error"], "checked": probe["at"],
            "claude_found": bool(runner.find_claude())}


def mcp_connect():
    claude = runner.find_claude()
    if not claude:
        raise RuntimeError(i18n.t("err.no_claude"))
    py = client_python()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    r = subprocess.run([claude, "mcp", "add", "--scope", "user", MCP_NAME, "--", py, str(MCP_SERVER)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, env=env, cwd=str(Path.home()))
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).decode("utf-8", "replace").strip()[-400:])


_usage_lock = threading.Lock()


def usage_for(slug):
    # Reading every transcript takes a few seconds the first time; later calls
    # only re-read files that changed. One reader at a time is enough.
    with _usage_lock:
        return usage.summary(slug)


def make_server(root, port):
    """Bind the server (port 0 = any free port). Returns (server, url)."""
    global ROOT
    ROOT = Path(os.path.expanduser(str(root))).resolve()
    ROOT.mkdir(parents=True, exist_ok=True)
    mimetypes.add_type("image/svg+xml", ".svg")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    port = server.server_address[1]
    ALLOWED_HOSTS.update({"127.0.0.1:%d" % port, "localhost:%d" % port})
    return server, "http://127.0.0.1:%d/?k=%s" % (port, KEY)
