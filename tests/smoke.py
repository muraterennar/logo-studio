#!/usr/bin/env python3
"""Smoke test: no browser, no window, no AI. Run with: python3 tests/smoke.py

Checks that the language file is complete, that project names turn into safe
folder names, and that the MCP server answers a client and can take a project
from brief to saved concept.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        sys.exit(1)


def main():
    lang = json.loads((ROOT / "studio" / "lang.json").read_text(encoding="utf-8"))
    base = set(lang["strings"][lang["default"]])
    for code, strings in lang["strings"].items():
        check(set(strings) == base, "language %r has the same %d keys as the default" % (code, len(base)))
        check(all(str(v).strip() for v in strings.values()), "language %r has no empty text" % code)

    for name in ("icon.svg", "icon.png", "icon.ico"):
        check((ROOT / "studio" / name).stat().st_size > 0, "app icon %s is present" % name)

    import studio
    check(studio.slugify("Çağrı Kahve") == "cagri-kahve", "slug strips Turkish accents")
    check(studio.slugify("Straße Café") == "strasse-cafe", "slug handles ß and é")
    check(studio.slugify("../../etc") == "etc", "slug cannot leave the projects folder")

    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, LOGO_STUDIO_ROOT=tmp)
        proc = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "mcp_server.py")], env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        n = [0]

        def rpc(method, params=None):
            n[0] += 1
            msg = {"jsonrpc": "2.0", "id": n[0], "method": method}
            if params is not None:
                msg["params"] = params
            proc.stdin.write((json.dumps(msg) + "\n").encode())
            proc.stdin.flush()
            return json.loads(proc.stdout.readline().decode("utf-8"))

        def call(tool, **args):
            r = rpc("tools/call", {"name": tool, "arguments": args})["result"]
            return r["isError"], r["content"][0]["text"]

        init = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                  "clientInfo": {"name": "smoke", "version": "0"}})["result"]
        check(init["serverInfo"]["name"] == "logo-studio", "server introduces itself")
        tools = [t["name"] for t in rpc("tools/list")["result"]["tools"]]
        check(len(tools) == 12 and all(t.startswith("logo_") for t in tools), "12 logo_ tools are listed")
        err, text = call("logo_guidelines")
        check(not err and "Logo design guide" in text, "the design guide is served")
        err, text = call("logo_save_brief", name="Acme Coffee", about="test", primary="#7A3E1D")
        check(not err and json.loads(text)["slug"] == "acme-coffee", "a brief creates a project")
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256"><circle cx="128" cy="128" r="90"/></svg>'
        err, _ = call("logo_write_concept", slug="acme-coffee", concept="01", variant="icon", svg=svg)
        check(not err and (Path(tmp) / "acme-coffee" / "concepts" / "01-icon.svg").exists(), "a concept is saved")
        err, _ = call("logo_write_concept", slug="acme-coffee", concept="01", variant="icon",
                      svg=svg.replace("<circle", "<script>1</script><circle"))
        check(err, "an SVG with a script is refused")
        err, _ = call("logo_write_concept", slug="../x", concept="01", variant="icon", svg=svg)
        check(err, "a slug that tries to leave the folder is refused")
        err, text = call("logo_get_project", slug="acme-coffee")
        check(not err and json.loads(text)["state"] == "concepts", "the project reports its state")
        proc.stdin.close()
        proc.wait(timeout=10)

        os.environ["LOGO_STUDIO_TRASH"] = str(Path(tmp) / "bin")
        studio.ROOT = Path(tmp)
        gone = studio.trash_project(Path(tmp) / "acme-coffee")
        check(not (Path(tmp) / "acme-coffee").exists() and (gone / "brief.json").exists(),
              "deleting a project moves it to the trash, files intact")
        try:
            studio.trash_project(Path(tmp))
            check(False, "a folder that is not a project cannot be deleted")
        except ValueError:
            check(True, "a folder that is not a project cannot be deleted")
    print("all good")


if __name__ == "__main__":
    main()
