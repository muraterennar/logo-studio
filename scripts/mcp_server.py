#!/usr/bin/env python3
"""Logo Studio MCP server (stdio).

Lets any MCP client (other Claude Code sessions, Claude Desktop, ...) work on
Logo Studio projects in ~/logos: read and write briefs, save SVG concepts,
render them to look at, list fonts, produce final files, and read token usage.

Standard library only: the official MCP SDK needs Python 3.10+, and this has to
run on the system Python. It speaks newline-delimited JSON-RPC 2.0 on stdio.

Register for every Claude Code session:
  claude mcp add --scope user logo-studio -- python3 <this file>
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PROTOCOL_OUT = sys.stdout.buffer   # the protocol owns stdout (as UTF-8 bytes, whatever the console is)...
sys.stdout = sys.stderr            # ...so nothing else may print there

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import i18n     # noqa: E402
import paths    # noqa: E402
import preview  # noqa: E402
import studio   # noqa: E402
import usage    # noqa: E402

ROOT = Path(os.path.expanduser(os.environ.get("LOGO_STUDIO_ROOT") or "~/logos")).resolve()
studio.ROOT = ROOT
GUIDE = HERE.parent / "DESIGN_GUIDE.md"
try:
    VERSION = (HERE.parent / "VERSION").read_text(encoding="utf-8").strip()
except OSError:
    VERSION = "0"
VARIANT_RE = re.compile(r"^[a-z0-9]{2,20}$")
CONCEPT_RE = re.compile(r"^\d{2}$")
INSTRUCTIONS = (
    "Logo Studio: design logos as hand-written SVG and manage them as projects in ~/logos. Works with any "
    "model. Asked to listen to Logo Studio: call logo_wait_for_work in a loop. Asked to do pending work: "
    "call logo_next_task. Call logo_guidelines before designing. Typical flow: logo_save_brief (or logo_get_project "
    "for an existing brief) -> logo_list_fonts -> logo_write_concept for each file -> "
    "logo_render_preview and look at the images, fix, repeat -> when the user picks one, "
    "logo_finalize. The user can watch everything in the Logo Studio desktop app (logo_open_studio).")


CLIENT = {"name": "AI"}      # filled in from the client's initialize message
LISTENERS = studio.LISTENERS


BRIEF_CHOICES = {
    "types": ["lockup", "icon", "wordmark", "monogram", "emblem"],
    "styles": ["minimal", "geometric", "modern", "elegant", "friendly", "bold", "retro", "playful"],
    "feelings": ["trust", "energy", "calm", "premium", "fun", "serious", "natural", "innovative"],
    "detail": ["simple", "balanced", "detailed"],
    "font_mood": ["auto", "sans", "geometric", "serif", "rounded", "condensed"],
    "letter_case": ["auto", "title", "upper", "lower"],
}
# The font and export scripts need fontTools. The desktop installer puts it in the app's own
# Python environment; use that one when it exists, so a bare system Python is enough here.
_APP_PY = paths.app_python()


def _python_with_fonttools():
    for py in (sys.executable, str(_APP_PY)):
        try:
            if subprocess.run([py, "-c", "import fontTools"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=20).returncode == 0:
                return py
        except (OSError, subprocess.TimeoutExpired):
            pass
    return sys.executable


SCRIPT_PY = _python_with_fonttools()


class ToolError(Exception):
    pass


def project_dir(slug, must_exist=True):
    if not studio.SLUG_RE.match(str(slug or "")):
        raise ToolError("Invalid slug %r. Use the slug from logo_list_projects or logo_save_brief "
                        "(lowercase letters, digits and dashes)." % slug)
    p = ROOT / slug
    if must_exist and not (p / "brief.json").exists():
        known = ", ".join(sorted(d.name for d in ROOT.iterdir() if (d / "brief.json").exists())) \
            if ROOT.is_dir() else ""
        raise ToolError("No project %r. Existing projects: %s. Create one with logo_save_brief."
                        % (slug, known or "none"))
    return p


def run_script(name, *args, ok=(0,)):
    r = subprocess.run([SCRIPT_PY, str(HERE / name)] + [str(a) for a in args],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    out = (r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")).strip()
    if r.returncode not in ok:
        raise ToolError("%s failed: %s" % (name, out[-800:]))
    return r.returncode, out


def text(obj):
    return [{"type": "text", "text": obj if isinstance(obj, str) else
             json.dumps(obj, ensure_ascii=False, indent=1)}]


# ------------------------------------------------------------------ tools

def t_guidelines(a):
    """The design guide, word for word, for whatever model is connected, plus how its steps map
    onto these tools."""
    guide = GUIDE.read_text(encoding="utf-8") if GUIDE.exists() else ""
    return text(
        guide + "\n\n## Doing these steps with the logo_ tools\n\n"
        "- The brief and what is expected next: logo_get_project (its \"next\" field).\n"
        "- Check fonts (section 4): logo_list_fonts with `text` set to the brand name.\n"
        "- Save each file (section 6): logo_write_concept. `concept` is the two-digit number, `variant` "
        "is icon, lockup, wordmark, monogram or emblem, `ondark` true for the dark-background version.\n"
        "- Render and look (section 7): logo_render_preview returns one image per concept showing it on "
        "light, dark and brand backgrounds, at 64/32/16 px and in one color. If your client cannot show "
        "images to you, say so to the user instead of skipping the review.\n"
        "- Final files (section 9): logo_finalize, with `fonts` set to the font files you designed with.\n"
        "- The user looks at the results in the Logo Studio desktop app; you do not need to show files.")


def t_list(a):
    items = []
    if ROOT.is_dir():
        for p in ROOT.iterdir():
            if p.is_dir() and studio.SLUG_RE.match(p.name) and (p / "brief.json").exists():
                s = studio.summary(p)
                items.append({"slug": s["slug"], "name": s["name"], "state": s["state"],
                              "concept_files": len(studio.concept_files(p)), "updated": s["updated"]})
    items.sort(key=lambda x: -x["updated"])
    for it in items:
        it["updated"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(it.pop("updated")))
    return text({"folder": str(ROOT), "projects": items,
                 "states": "brief = no concepts yet; concepts = waiting for the user's feedback; "
                           "waiting = feedback or a changed brief is waiting to be applied; final = done"})


def t_get(a):
    p = project_dir(a.get("slug"))
    d = studio.detail(p)
    concepts = [{"id": c["id"], "title": c["title"], "desc": c["desc"],
                 "files": sorted(f.name for f in studio.concept_files(p) if f.name.startswith(c["id"] + "-"))}
                for c in d["concepts"]]
    fb = d["feedback"] or {}
    hint = {"brief": "No concepts yet: design them from the brief.",
            "concepts": "Concepts are waiting for the user's feedback in Logo Studio.",
            "final": "Final files exist.",
            "waiting": ("The user asked for final files of concept %s: call logo_finalize." % fb.get("favorite"))
            if fb.get("action") == "finalize" else
            "Feedback or a changed brief is waiting: apply it and rewrite the concepts."}[d["state"]]
    return text({"slug": d["slug"], "folder": d["path"], "state": d["state"], "next": hint,
                 "language": "Write <title>/<desc> and talk to the user in %s unless they use another "
                             "language." % i18n.language_name(),
                 "brief": d["brief"], "feedback": fb, "concepts": concepts,
                 "final_files": [f["name"] for f in d["final"]]})


def t_next(a):
    todo = []
    if ROOT.is_dir():
        for p in sorted(ROOT.iterdir()):
            if p.is_dir() and studio.SLUG_RE.match(p.name) and (p / "brief.json").exists():
                state = studio.state_of(p)
                if state in ("brief", "waiting"):
                    fb = studio.read_json(p / "feedback.json", {})
                    job = "design the first concepts from the brief" if state == "brief" else (
                        "produce the final files for concept %s" % fb.get("favorite")
                        if fb.get("action") == "finalize" else "apply the user's feedback and redraw")
                    todo.append({"slug": p.name, "name": studio.read_json(p / "brief.json", {}).get("name"),
                                 "task": job})
    if not todo:
        return text("Nothing is waiting. Every project either has concepts waiting for the user's feedback "
                    "in the Logo Studio app, or is finished.")
    return text({"waiting": todo,
                 "how": "For each: call logo_guidelines once, then logo_get_project(slug) and follow its "
                        "\"next\" field. Check your drawings with logo_render_preview before you finish."})


def _task_for(p):
    fb = studio.read_json(p / "feedback.json", {})
    state = studio.state_of(p)
    if state == "brief":
        return "design the first concepts from the brief"
    if fb.get("action") == "finalize":
        return "produce the final files for concept %s" % fb.get("favorite")
    return "apply the user's feedback and redraw"


def t_wait(a):
    """Block until the user presses a button in the app (or the wait runs out)."""
    limit = min(110, max(5, int(a.get("timeout_seconds") or 50)))
    beat = LISTENERS / ("%d.json" % os.getpid())
    LISTENERS.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + limit
    if True:   # the heartbeat file is left to age out, so the app does not flicker between two waits
        while time.time() < deadline:
            studio.write_json(beat, {"client": CLIENT["name"], "at": time.time()})
            if ROOT.is_dir():
                for p in sorted(ROOT.iterdir()):
                    req = studio.live_request(p) if p.is_dir() else None
                    if req and not req.get("picked_at"):
                        req.update(picked_at=time.time(), client=CLIENT["name"])
                        studio.write_json(p / ".request.json", req)
                        return text({"work": {"slug": p.name, "task": _task_for(p),
                                              "name": studio.read_json(p / "brief.json", {}).get("name")},
                                     "how": "Call logo_guidelines if you have not yet, then logo_get_project for "
                                            "this slug and follow its \"next\" field. Check your drawings with "
                                            "logo_render_preview.",
                                     "then": "When you are done, tell the user briefly what you made and call "
                                             "logo_wait_for_work again to keep listening."})
            time.sleep(1.0)
    return text("Nothing was sent yet. Call logo_wait_for_work again right away to keep listening; the user "
                "starts work with a button in the Logo Studio app. Stop only if the user tells you to.")


def t_save_brief(a):
    for key in ("primary", "secondary"):
        if a.get(key) and not re.match(r"^#[0-9a-fA-F]{6}$", str(a[key])):
            raise ToolError("%s must be a color as #RRGGBB (for example #1F4D3A), not %r." % (key, a[key]))
    for key, allowed in BRIEF_CHOICES.items():
        got = a.get(key)
        bad = [x for x in (got if isinstance(got, list) else [got] if got else []) if x not in allowed]
        if bad:
            raise ToolError("%s: %s is not a valid choice. Use: %s." % (key, ", ".join(map(str, bad)),
                                                                     ", ".join(allowed)))
    brief = studio.clean_brief(a)
    slug = str(a.get("slug") or "")
    if slug:
        project_dir(slug)
        old = studio.read_json(ROOT / slug / "brief.json", {})
        for key in list(brief):          # an update only changes the fields that were passed
            if key not in a:
                brief[key] = old.get(key, brief[key])
    if not brief["name"]:
        raise ToolError("name is required: the brand name exactly as it should appear in the logo.")
    if not slug:
        base = slug = studio.slugify(brief["name"])
        n = 2
        while (ROOT / slug).exists():
            slug = "%s-%d" % (base[:56], n)
            n += 1
        old = {}
        if not brief["types"]:
            brief["types"] = ["lockup", "icon"]
        brief["color_mode"] = "pick" if brief["primary"] else "auto"
    if "primary" in a:
        brief["color_mode"] = "pick" if brief["primary"] else "auto"
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    brief.update(slug=slug, created=old.get("created", now), updated=now)
    studio.write_json(ROOT / slug / "brief.json", brief)
    return text({"slug": slug, "folder": str(ROOT / slug), "brief": brief,
                 "next": "Design the concepts and save them with logo_write_concept."})


def t_fonts(a):
    args = ["list"]
    if a.get("query"):
        args.append(a["query"])
    if a.get("text"):
        args += ["--text", a["text"]]
    _, out = run_script("fonts.py", *args)
    lines = out.splitlines()
    limit = 120
    more = "\n... %d more; narrow it with `query`." % (len(lines) - limit) if len(lines) > limit else ""
    return text("family | style | file (pass this to logo_finalize `fonts`)\n" + "\n".join(lines[:limit]) + more)


ALLOWED_TAGS = {"svg", "g", "defs", "title", "desc", "path", "rect", "circle", "ellipse", "line",
                "polyline", "polygon", "text", "tspan", "linearGradient", "radialGradient", "stop",
                "clipPath", "mask", "use", "symbol"}


def check_svg(svg):
    """Refuse anything that is not plain, self-contained vector art. The file is parsed and every
    element and attribute is checked, because a pattern search alone is easy to slip past."""
    if len(svg) > 300000:
        raise ToolError("The SVG is larger than 300 KB; a logo file should be a few KB.")
    if re.search(r"<!DOCTYPE|<!ENTITY", svg, re.I):
        raise ToolError("Remove the DOCTYPE/ENTITY declaration; a logo file needs neither.")
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as e:
        raise ToolError("svg is not well-formed XML: %s" % e)
    if root.tag.split("}")[-1] != "svg":
        raise ToolError("The root element must be <svg xmlns=\"http://www.w3.org/2000/svg\" ...>.")
    box = re.split(r"[\s,]+", (root.get("viewBox") or "").strip())
    try:
        ok = len(box) == 4 and float(box[2]) > 0 and float(box[3]) > 0
    except ValueError:
        ok = False
    if not ok:
        raise ToolError("Give the <svg> a viewBox of four numbers with a positive width and height "
                        "(icons: \"0 0 256 256\"), and no fixed width/height.")
    for el in root.iter():
        tag = el.tag.split("}")[-1] if isinstance(el.tag, str) else "?"
        if tag not in ALLOWED_TAGS:
            raise ToolError("<%s> is not allowed in a logo file. Use shapes, paths, text and gradients "
                            "only: no scripts, styles, images, filters or foreignObject." % tag)
        for name, value in el.attrib.items():
            attr = name.split("}")[-1].lower()
            if attr.startswith("on"):
                raise ToolError("Event handler attributes (%s) are not allowed." % attr)
            if attr == "href" and not value.strip().startswith("#"):
                raise ToolError("References must point inside the file (href=\"#id\"), not to %r." % value[:60])
            if re.search(r"url\(\s*['\"]?(?!#)", value, re.I) or "@import" in value.lower() \
                    or "javascript:" in value.lower():
                raise ToolError("External references are not allowed (%s=%r)." % (attr, value[:60]))
    return root


def t_write(a):
    p = project_dir(a.get("slug"))
    concept, variant, svg = str(a.get("concept") or ""), str(a.get("variant") or "").lower(), str(a.get("svg") or "")
    if not CONCEPT_RE.match(concept):
        raise ToolError("concept must be two digits, e.g. \"01\".")
    if not VARIANT_RE.match(variant) or variant == "ondark":
        raise ToolError("variant must be a short lowercase word: icon, lockup, wordmark, monogram or emblem.")
    check_svg(svg)
    name = "%s-%s%s.svg" % (concept, variant, "-ondark" if a.get("ondark") else "")
    (p / "concepts").mkdir(exist_ok=True)
    (p / "concepts" / name).write_text(svg if svg.endswith("\n") else svg + "\n", encoding="utf-8")
    return text({"saved": str(p / "concepts" / name),
                 "next": "When all files are written, call logo_render_preview and look at the result."})


def t_render(a):
    p = project_dir(a.get("slug"))
    if not studio.concept_files(p):
        raise ToolError("This project has no concept files yet. Write them with logo_write_concept.")
    brief = studio.read_json(p / "brief.json", {})
    args = [p, "--shots", "--name", brief.get("name") or p.name]
    if brief.get("primary"):
        args += ["--brand", brief["primary"]]
    _, out = run_script("preview.py", *args)
    shots = sorted((p / "shots").glob("*.png")) if (p / "shots").is_dir() else []
    want = str(a.get("concept") or "")
    if want:
        shots = [s for s in shots if s.stem == want]
    if not shots:
        raise ToolError("No preview could be rendered%s. %s" % (" for concept " + want if want else "", out[-300:]))
    content = text("Each image shows one concept on light, dark and brand backgrounds, at 64/32/16 px, "
                   "and in one color. Check for clipped text, a mark that vanishes on dark, small sizes "
                   "that turn into a blob, and fallback fonts. Files: " + ", ".join(str(s) for s in shots[:6]))
    for s in shots[:6]:
        content.append({"type": "image", "mimeType": "image/png",
                        "data": base64.b64encode(s.read_bytes()).decode("ascii")})
    return content


def t_finalize(a):
    p = project_dir(a.get("slug"))
    concept = str(a.get("concept") or "")
    groups = preview.collect(p / "concepts") if (p / "concepts").is_dir() else {}
    if concept not in groups:
        raise ToolError("No concept %r. Available: %s." % (concept, ", ".join(sorted(groups)) or "none"))
    fonts = [str(f) for f in (a.get("fonts") or [])]
    try:
        widths = [int(x) for x in (a.get("png_sizes") or [512, 1024, 2048])][:8]
    except (TypeError, ValueError):
        widths = []
    if not widths or any(w < 16 or w > 8192 for w in widths):
        raise ToolError("png_sizes must be a list of widths between 16 and 8192 pixels.")
    sizes = ",".join(str(w) for w in widths)
    final = p / "final"
    final.mkdir(exist_ok=True)
    for old in final.iterdir():          # exports of an earlier pick would otherwise sit next to the new ones
        if old.is_file() and re.match(r"^(%s-.*\.(svg|png)|favicon.*|icon-\d+\.png|apple-touch-icon\.png)$"
                                      % re.escape(p.name), old.name):
            old.unlink()
    made, warnings = [], []
    if not fonts:       # check before writing anything, so a refusal leaves no half-made set
        for files in groups[concept].values():
            for src in files.values():
                if "<text" in src.read_text(encoding="utf-8", errors="replace"):
                    raise ToolError("%s contains live text. Pass `fonts` (file paths from logo_list_fonts, "
                                    "optionally as \"Family=path\") so the text can be turned into paths."
                                    % src.name)
    for variant, files in sorted(groups[concept].items()):
        for kind, src in sorted(files.items()):
            name = "%s-%s%s" % (p.name, variant, "-ondark" if kind == "dark" else "")
            dest = final / (name + ".svg")
            if "<text" in src.read_text(encoding="utf-8", errors="replace"):
                font_args = []
                for f in fonts:
                    font_args += ["--font", f]
                code, out = run_script("fonts.py", "outline", src, "-o", dest, *font_args, ok=(0, 2))
                if code == 2:
                    warnings.append("%s: %s" % (src.name, out))
            else:
                shutil.copyfile(str(src), str(dest))
            run_script("export.py", dest, "--out", final, "--name", name, "--sizes", sizes)
            if variant == "icon" and kind == "base":
                bg = str(a.get("favicon_background") or "#ffffff")
                if not re.match(r"^#[0-9a-fA-F]{3,8}$", bg):
                    raise ToolError("favicon_background must be a hex color like #ffffff.")
                try:
                    run_script("export.py", dest, "--out", final, "--favicon", "--bg", bg)
                except ToolError as e:
                    warnings.append("favicon skipped: %s" % e)
            made.append(dest.name)
    return text({"folder": str(final), "svg": made,
                 "all_files": sorted(f.name for f in final.iterdir() if f.is_file()),
                 "warnings": warnings,
                 "next": "Fix the warnings and run again." if warnings else
                         "Done. The files are in the Final tab of Logo Studio."})


def t_usage(a):
    slug = a.get("slug")
    if slug:
        project_dir(slug)
    u = usage.summary(slug)
    out = {"today_all_claude_code_sessions": u["today"], "plan_limits": u["limits"],
           "note": "Token counts come from local Claude Code transcripts (unofficial). Plan limits are "
                   "the last values Claude Code reported; null means none has been seen yet."}
    if slug:
        out["project"] = u.get("project")
        out["last_turn"] = u.get("last_turn")
    return text(out)


def t_open(a):
    app = Path.home() / "Applications" / "Logo Studio.app"
    if sys.platform == "darwin" and app.exists():
        subprocess.Popen(["open", str(app)])
        return text("Opened Logo Studio.")
    if sys.platform != "darwin" and paths.app_python().exists():
        subprocess.Popen([str(paths.app_python()), str(HERE / "studio_app.py")])
        return text("Opened Logo Studio.")
    return text("The desktop app is not installed. Install it with: python3 %s" % (HERE / "install_desktop.py"))


S = {"type": "string"}
SLUG = {"type": "string", "description": "Project slug, e.g. \"acme-coffee\" (from logo_list_projects)."}
CHIPS = lambda options: {"type": "array", "items": {"type": "string", "enum": options}}  # noqa: E731
RO = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
RW = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}

TOOLS = [
    ("logo_guidelines", t_guidelines, RO,
     "Design rules for logos made with these tools (SVG rules, typography, what to check in a preview, "
     "how to finish). Read this once before designing.", {}, []),
    ("logo_next_task", t_next, RO,
     "What is waiting to be done in Logo Studio: projects whose brief has no concepts yet, or whose user "
     "left feedback or asked for final files. Start here when asked to do the pending Logo Studio work.",
     {}, []),
    ("logo_wait_for_work", t_wait, RW,
     "Listen for work the user sends from the Logo Studio app: waits (up to timeout_seconds) until they press "
     "a button there, then returns what to do. Use this when asked to listen to Logo Studio, and call it "
     "again after finishing each job and whenever it returns with nothing.",
     {"timeout_seconds": {"type": "integer", "minimum": 5, "maximum": 110,
                          "description": "How long to wait before returning empty-handed. Default 50."}}, []),
    ("logo_list_projects", t_list, RO,
     "List the Logo Studio projects in ~/logos with their state.", {}, []),
    ("logo_get_project", t_get, RO,
     "One project in full: the brief, the user's feedback (favorite concept, notes, requested action), "
     "the concept files, the final files, and what to do next.", {"slug": SLUG}, ["slug"]),
    ("logo_save_brief", t_save_brief, RW,
     "Create a project from a brief, or update one (pass slug; only the fields you pass change). "
     "Returns the slug.",
     {"slug": {"type": "string", "description": "Omit to create a new project."},
      "name": {"type": "string", "description": "Brand name exactly as it should appear, e.g. \"Acme Coffee\"."},
      "tagline": S, "about": {"type": "string", "description": "What the brand does and for whom."},
      "types": CHIPS(BRIEF_CHOICES["types"]),
      "styles": CHIPS(BRIEF_CHOICES["styles"]),
      "feelings": CHIPS(BRIEF_CHOICES["feelings"]),
      "detail": {"type": "string", "enum": BRIEF_CHOICES["detail"]},
      "primary": {"type": "string", "description": "Brand color as #RRGGBB. Omit to let the designer choose."},
      "secondary": {"type": "string", "description": "Optional second color as #RRGGBB."},
      "font_mood": {"type": "string", "enum": BRIEF_CHOICES["font_mood"]},
      "letter_case": {"type": "string", "enum": BRIEF_CHOICES["letter_case"]},
      "symbol_idea": S, "avoid": S, "notes": S,
      "concepts": {"type": "integer", "minimum": 2, "maximum": 6}}, []),
    ("logo_list_fonts", t_fonts, RO,
     "Installed fonts usable for the name in a logo. Use `text` with the brand name to keep only fonts "
     "that contain all of its characters. A scan without `query` takes about 15 seconds.",
     {"query": {"type": "string", "description": "Part of a family name, e.g. \"avenir\"."},
      "text": {"type": "string", "description": "The brand name, e.g. \"Çağrı Kahve\"."}}, []),
    ("logo_write_concept", t_write, RW,
     "Save one SVG file of a concept (overwrites the same concept/variant). The file appears in "
     "Logo Studio within seconds.",
     {"slug": SLUG,
      "concept": {"type": "string", "description": "Two digits, e.g. \"01\"."},
      "variant": {"type": "string", "description": "icon, lockup, wordmark, monogram or emblem."},
      "svg": {"type": "string", "description": "Complete SVG document with xmlns and viewBox."},
      "ondark": {"type": "boolean", "description": "true: this is the version for dark backgrounds."}},
     ["slug", "concept", "variant", "svg"]),
    ("logo_render_preview", t_render, RW,
     "Render the project's concepts and return them as images (light, dark and brand backgrounds, "
     "small sizes, one color) so you can check your work. Up to 6 concepts per call.",
     {"slug": SLUG, "concept": {"type": "string", "description": "Only this concept, e.g. \"02\"."}}, ["slug"]),
    ("logo_finalize", t_finalize, RW,
     "Produce the final files for one concept in the project's final/ folder: SVGs with text turned "
     "into paths, transparent PNGs, and a favicon set from the icon.",
     {"slug": SLUG, "concept": {"type": "string", "description": "The chosen concept, e.g. \"02\"."},
      "fonts": {"type": "array", "items": S,
                "description": "Font files for the text, from logo_list_fonts: \"/path/Font.ttc#0\" as the "
                               "default, or \"Family Name=/path/Font.ttc#0\" per font-family."},
      "png_sizes": {"type": "array", "items": {"type": "integer", "minimum": 16, "maximum": 8192},
                    "description": "PNG widths in px. Default 512, 1024, 2048."},
      "favicon_background": {"type": "string", "description": "Background for the iOS icon, default #ffffff."}},
     ["slug", "concept"]),
    ("logo_usage", t_usage, RO,
     "Token usage today and for one project, and the remaining plan limits (5-hour and weekly).",
     {"slug": {"type": "string", "description": "Optional project slug."}}, []),
    ("logo_open_studio", t_open, RW,
     "Open the Logo Studio desktop app, where the user fills in briefs and reviews concepts.", {}, []),
]
BY_NAME = {t[0]: t for t in TOOLS}


def tool_list():
    return [{"name": name, "description": desc, "annotations": ann,
             "inputSchema": {"type": "object", "properties": props, "required": req,
                             "additionalProperties": False}}
            for name, _, ann, desc, props, req in TOOLS]


def call_tool(params):
    name = params.get("name")
    if name not in BY_NAME:
        return {"content": text("Unknown tool %r." % name), "isError": True}
    args = params.get("arguments") or {}
    missing = [r for r in BY_NAME[name][5] if args.get(r) in (None, "")]
    try:
        if missing:
            raise ToolError("Missing required argument(s): %s." % ", ".join(missing))
        return {"content": BY_NAME[name][1](args), "isError": False}
    except ToolError as e:
        return {"content": text(str(e)), "isError": True}
    except Exception as e:  # a tool must answer, never take the server down
        return {"content": text("%s: %s" % (type(e).__name__, e)), "isError": True}


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None                      # a notification: nothing to answer
    if method == "initialize":
        info = (msg.get("params") or {}).get("clientInfo") or {}
        CLIENT["name"] = str(info.get("title") or info.get("name") or "AI")[:40]
        version = (msg.get("params") or {}).get("protocolVersion") or "2025-06-18"
        result = {"protocolVersion": version, "capabilities": {"tools": {}, "prompts": {}},
                  "serverInfo": {"name": "logo-studio", "version": VERSION},
                  "instructions": INSTRUCTIONS}
    elif method == "prompts/list":
        result = {"prompts": [{"name": "logo_studio_work",
                               "description": "Do the work that is waiting in Logo Studio.",
                               "arguments": [{"name": "project", "description": "Project name or slug (optional)",
                                              "required": False}]}]}
    elif method == "prompts/get":
        which = ((msg.get("params") or {}).get("arguments") or {}).get("project")
        ask = ("Do the pending Logo Studio work for the project %r." % which) if which else \
            "Do the work that is waiting in Logo Studio."
        result = {"description": "Logo Studio work", "messages": [{"role": "user", "content": {
            "type": "text", "text": ask + " Use the logo_ tools: start with logo_next_task, read "
            "logo_guidelines, and check your drawings with logo_render_preview before finishing."}}]}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": tool_list()}
    elif method == "tools/call":
        result = call_tool(msg.get("params") or {})
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "Method not found: %s" % method}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", "replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            reply = handle(msg) if isinstance(msg, dict) else None
        if reply is not None:
            PROTOCOL_OUT.write((json.dumps(reply, ensure_ascii=False) + "\n").encode("utf-8"))
            PROTOCOL_OUT.flush()


if __name__ == "__main__":
    main()
