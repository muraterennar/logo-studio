"""Optional automatic runner for Logo Studio.

Logo Studio does not need any particular AI: the drawing is done by whatever
assistant is connected to the logo-studio MCP server. This module only exists
for the "Generate" button, which can start a command-line agent in the
background so the user does not have to switch apps. Which one is a setting:

  mcp     nothing is started; the user asks their connected AI app
  claude  Claude Code (`claude -p`), with live progress from its stream
  custom  any other command-line agent, from a command the user typed

Every engine gets the same instruction, which tells the agent to work through
the logo-studio MCP tools. One job at a time.
"""
import atexit
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import i18n

MODELS = {"": None, "sonnet": "sonnet", "haiku": "haiku", "opus": "opus", "fable": "fable"}
MAX_SECONDS = 40 * 60
MCP_NAME = "logo-studio"
JOBS = {}                 # slug -> job
_lock = threading.Lock()

PROMPT = """You are the designer for a Logo Studio project. Work only through the tools of the "{server}" MCP server (their names start with logo_). Project slug: {slug}

1. Call logo_guidelines once, then logo_get_project for this slug.
2. Do what its "next" field says:
   - no concepts yet: design them from the brief. Check fonts with logo_list_fonts, save every file with logo_write_concept, then call logo_render_preview, look at the images, fix what is wrong and render again.
   - feedback is waiting: apply it to the concepts in the same way.
   - final files were requested: call logo_finalize for the favorite concept.

You are running unattended, started by the Logo Studio desktop app:
- Do not ask questions. Make reasonable choices and say which ones you made.
- Write the <title> and <desc> of the SVGs, and your final summary (2-4 sentences: what you made and what the user should look at in the app), in {language}."""


class RunError(Exception):
    """Carries a lang.json key so the message can be shown in the user's language."""

    def __init__(self, key, **values):
        super().__init__(key)
        self.key, self.values = key, values

    def text(self):
        return i18n.t(self.key, **self.values)


def find_claude():
    home = Path.home()
    for c in (shutil.which("claude"), home / ".local/bin/claude", home / ".claude/local/claude",
              "/opt/homebrew/bin/claude", "/usr/local/bin/claude"):
        if c and Path(c).exists():
            return str(c)
    try:   # a Finder-launched app has a bare PATH; ask the user's login shell
        out = subprocess.run([os.environ.get("SHELL", "/bin/zsh"), "-lc", "command -v claude"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
        path = out.stdout.decode().strip().splitlines()[-1] if out.stdout.strip() else ""
        return path if path and Path(path).exists() else None
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None


def engine():
    """The chosen engine; until the user chooses, Claude Code if it is installed, else MCP only."""
    chosen = i18n.settings()["engine"]
    return chosen or ("claude" if find_claude() else "mcp")


def _activity(block):
    """(lang.json key, argument) describing a tool call, shown as live progress."""
    name, inp = block.get("name", ""), block.get("input") or {}
    tool = name.split("__")[-1]
    if tool == "logo_write_concept":
        return "act.draw", "%s-%s%s.svg" % (inp.get("concept", ""), inp.get("variant", ""),
                                             "-ondark" if inp.get("ondark") else "")
    known = {"logo_render_preview": "act.preview", "logo_list_fonts": "act.fonts",
             "logo_finalize": "act.export", "logo_guidelines": "act.skill"}
    if tool in known:
        return known[tool], ""
    if tool.startswith("logo_"):
        return "act.tool", tool
    return "act.working", ""


def _public(job):
    out = {k: job.get(k) for k in ("state", "started", "ended", "steps", "output_tokens", "result",
                                   "model", "cost_usd", "engine")}
    key, arg = job.get("act") or ("act.working", "")
    out["activity"] = i18n.t(key, f=arg)
    err = job.get("error")
    out["error"] = i18n.t(err[0], **err[1]) if isinstance(err, tuple) else (err or "")
    return out


def get(slug):
    job = JOBS.get(slug)
    return _public(job) if job else None


def running():
    return [s for s, j in JOBS.items() if j["state"] == "running"]


def _save_limits(info):
    """Claude Code reports its plan windows while it runs; keep the usage panel fresh."""
    try:
        import usage
        windows = {}
        for key, w in (info.get("unifiedWindows") or {}).items():
            if key in ("five_hour", "seven_day") and w.get("utilization") is not None:
                windows[key] = {"used_percentage": round(float(w["utilization"]) * 100, 1),
                                "resets_at": w.get("resetsAt")}
        if not windows:
            return
        try:
            old = json.loads(usage.LIMITS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        merged = dict(old.get("rate_limits") or {})
        merged.update(windows)
        old.update(rate_limits=merged, seen_at=time.time())
        usage.LIMITS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = usage.LIMITS_FILE.with_suffix(".tmp.run")
        tmp.write_text(json.dumps(old), encoding="utf-8")
        tmp.replace(usage.LIMITS_FILE)
    except Exception:
        pass


def _reader(job, proc, log_path):
    seen, tail = {}, []
    try:
        with open(log_path, "w", encoding="utf-8") as log:
            for raw in proc.stdout:
                line = raw.decode("utf-8", "replace")
                log.write(line)
                log.flush()
                tail = (tail + [line.strip()])[-12:]
                if job["engine"] != "claude":
                    continue                      # other agents: we only know that it is running
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                kind = ev.get("type")
                if kind == "assistant":
                    msg = ev.get("message") or {}
                    usage = msg.get("usage") or {}
                    seen[msg.get("id")] = int(usage.get("output_tokens") or 0)
                    job["output_tokens"] = sum(seen.values())
                    for block in msg.get("content") or []:
                        if block.get("type") == "tool_use":
                            job["act"] = _activity(block)
                            job["steps"] += 1
                elif kind == "result":
                    job["result"] = str(ev.get("result") or "")[:4000]
                    job["cost_usd"] = ev.get("total_cost_usd")
                    out = (ev.get("usage") or {}).get("output_tokens")
                    if out:
                        job["output_tokens"] = int(out)
                    job["denied"] = len(ev.get("permission_denials") or [])
                    if ev.get("is_error"):
                        job["error"] = job["result"] or str(ev.get("subtype") or "error")
                elif kind == "rate_limit_event":
                    _save_limits(ev.get("rate_limit_info") or {})
    except (OSError, ValueError):
        pass
    code = proc.wait()
    job["ended"] = time.time()
    if job["state"] == "cancelled":
        job["act"] = ("act.stopped", "")
    elif code != 0 or job.get("error"):
        job["state"] = "error"
        if not job.get("error"):
            job["error"] = "\n".join(tail[-3:]).strip()[-600:] or ("err.exit", {"n": code})
    else:
        job["state"] = "done"
        job["act"] = ("act.done", "")
        if job["engine"] != "claude":
            job["result"] = "\n".join(t for t in tail if t)[-1500:]


def start(project, slug, model=""):
    with _lock:
        busy = running()
        if busy:
            raise RunError("err.busy", slug=busy[0])
        eng = engine()
        prompt = PROMPT.format(server=MCP_NAME, slug=slug, language=i18n.language_name())
        # Start from a clean slate rather than inheriting another agent session's identity.
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
        extra_path = ["/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / ".local/bin")]
        if eng == "claude":
            claude = find_claude()
            if not claude:
                raise RunError("err.no_claude")
            # Claude Code gets the logo tools and nothing else: no shell, no file tools, no other
            # MCP servers, whatever the user's own settings allow. The server is passed in here, so
            # it works even when it was never registered with Claude Code.
            server = {"mcpServers": {MCP_NAME: {"command": sys.executable if sys.platform == "win32"
                                                else "/usr/bin/python3" if os.path.exists("/usr/bin/python3")
                                                else "python3",
                                                "args": [str(Path(__file__).with_name("mcp_server.py"))]}}}
            cmd = [claude, "-p", prompt, "--output-format", "stream-json", "--verbose",
                   "--tools", "", "--mcp-config", json.dumps(server), "--strict-mcp-config",
                   "--permission-mode", "dontAsk", "--allowedTools", "mcp__%s" % MCP_NAME]
            if MODELS.get(model):
                cmd += ["--model", MODELS[model]]
            extra_path.insert(0, str(Path(claude).parent))
        elif eng == "custom":
            template = i18n.settings()["command"].strip()
            if not template:
                raise RunError("err.no_command")
            parts = shlex.split(template)
            cmd = [prompt if p == "{prompt}" else p.replace("{prompt}", prompt) for p in parts]
            if "{prompt}" not in template:
                cmd.append(prompt)
        else:
            raise RunError("err.engine_mcp")
        env["PATH"] = os.pathsep.join(extra_path + [env.get("PATH", "/usr/bin:/bin")])
        try:
            proc = subprocess.Popen(cmd, cwd=str(project), env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except OSError as e:
            raise RunError("err.exit", n="%s (%s)" % (cmd[0], e.strerror or e))
        job = {"state": "running", "started": time.time(), "ended": None, "steps": 0, "output_tokens": 0,
               "act": ("act.start", "") if eng == "claude" else ("act.running", ""),
               "result": "", "error": "", "model": model if eng == "claude" else "", "cost_usd": None,
               "engine": eng, "proc": proc}
        JOBS[slug] = job
        threading.Thread(target=_reader, args=(job, proc, Path(project) / ".studio-run.log"),
                         daemon=True).start()
        timer = threading.Timer(MAX_SECONDS, lambda: cancel(slug) if job["state"] == "running" else None)
        timer.daemon = True
        timer.start()
        return _public(job)


def cancel(slug):
    job = JOBS.get(slug)
    if not job or job["state"] != "running":
        return False
    job["state"] = "cancelled"
    try:
        job["proc"].terminate()
    except OSError:
        pass
    return True


@atexit.register
def _stop_all():
    for slug in running():
        cancel(slug)
