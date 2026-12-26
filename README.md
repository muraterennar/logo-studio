# Logo Studio

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo.svg" alt="Logo Studio" width="340">
  </picture>
</p>

**English** | [Türkçe](README.tr.md) | [Deutsch](README.de.md)

A desktop app and an MCP server for designing logos with the AI model you
already use. You fill in a brief; an AI draws several concepts as clean SVG,
checks its own renders, and you review them on real surfaces before exporting
the final files. No image model, no API key, no cloud service of its own.

![A concept in Logo Studio: the logo on a light stage, at small sizes, on a business card and on a cap](docs/concept.png)

The app's own logo above was designed with Logo Studio.

## What it does

- **Brief form.** Brand name, what it does, logo types, style, feeling, color,
  lettering, ideas to use and things to avoid.
- **Any AI over MCP.** The `logo-studio` MCP server gives a connected model
  everything it needs: the brief, a design guide, tools to save SVG files,
  render them and look at the result, and to produce final files. It works with
  any app that supports MCP; it is not tied to one vendor.
- **Review where logos live.** Every concept is shown on light, dark,
  brand-color and one-color backgrounds, at 64/32/16 px, and on a business
  card, a cap, a T-shirt and an avatar.
- **Feedback rounds.** Mark a favorite, write notes per concept, ask for a new
  round or for the final files.
- **Final files.** SVG with the text converted to paths, transparent PNGs, and
  a favicon set (`favicon.ico`, `favicon.svg`, 16/32/192/512 px, Apple touch
  icon).
- **Three languages.** English, Turkish and German, from one language file.

![Business card, cap, T-shirt and avatar mockups](docs/mockups.png)

## How it works

```
 Logo Studio app  ──  writes brief.json / feedback.json  ──►  ~/logos/<project>/
        ▲                                                          │
        │ shows the files as they appear                            ▼
        └────────────  concepts/*.svg, final/*  ◄──  AI model, through the MCP tools
```

Logos are hand-written SVG, which suits geometric, minimal, monogram, badge
and wordmark logos. It does not suit mascots, 3D or painterly illustration.

## Requirements

- macOS or Windows. The desktop app uses the system web view through
  [pywebview](https://pywebview.flowrl.com/). Windows support is new and has
  not been tested on a Windows machine yet; the MCP server and scripts also run
  on Linux.
- Python 3.9 or newer
- A Chromium-family browser (Chrome, Chromium, Brave, Edge), or `rsvg-convert`,
  `resvg` or `cairosvg`, for rendering previews and PNGs
- `fontTools` (`pip install fonttools`) for listing fonts and converting text
  to paths
- An AI app that supports MCP

## Install

```sh
git clone https://github.com/muraterennar/logo-studio.git
cd logo-studio
python3 scripts/install_desktop.py
```

The installer creates a private Python environment (pywebview, fontTools) in
the app's data folder, and then a "Logo Studio" app in `~/Applications` on
macOS, or a "Logo Studio" shortcut on the Desktop and in the Start menu on
Windows (run it there as `py scripts\install_desktop.py`). The app runs from
the folder you cloned, so keep it.

To use it as a Claude Code skill as well, clone it to `~/.claude/skills/logo`.

## Connect an AI

The app has a "Connect an AI" page with these blocks ready to copy.

Most apps (Claude Desktop, Cursor, Gemini CLI, LM Studio and others) read a
JSON settings file with an `mcpServers` section:

```json
{
  "mcpServers": {
    "logo-studio": {
      "command": "/usr/bin/python3",
      "args": ["/path/to/logo-studio/scripts/mcp_server.py"]
    }
  }
}
```

Claude Code:

```sh
claude mcp add --scope user logo-studio -- /usr/bin/python3 /path/to/logo-studio/scripts/mcp_server.py
```

Codex CLI (`~/.codex/config.toml`):

```toml
[mcp_servers.logo-studio]
command = "/usr/bin/python3"
args = ["/path/to/logo-studio/scripts/mcp_server.py"]
```

## Use

1. Open Logo Studio and fill in a brief.
2. Get the AI to work. In Settings, "Who draws the logos?" decides what the
   app's buttons do:
   - **Any AI app connected over MCP.** Tell that app once: *"Listen to Logo
     Studio and do the work I send from the app."* From then on the button in
     Logo Studio is enough. (An MCP server cannot wake an app up by itself,
     which is why the app has to be listening.)
   - **Claude Code, started from here.** The button runs Claude Code in the
     background with the `logo-studio` tools only.
   - **Another command-line agent.** The button runs a command you enter.

   You can also just ask a connected app in plain words: *"Do the pending work
   in Logo Studio."*
3. Review the concepts, pick a favorite, write notes, and ask for a new round
   or for the final files. They land in `~/logos/<project>/final/`.
4. A project you no longer need can be deleted from its page. It is moved to
   the Trash, not erased.

![The brief form](docs/brief.png)

## MCP tools

| Tool | What it does |
|---|---|
| `logo_guidelines` | Returns the design guide; read before designing |
| `logo_wait_for_work` | Waits until the user presses a button in the app, then returns the job |
| `logo_next_task` | Lists what is waiting to be done |
| `logo_list_projects` | Lists projects and their state |
| `logo_get_project` | Brief, feedback, files and the next step for one project |
| `logo_save_brief` | Creates a project or updates its brief |
| `logo_list_fonts` | Installed fonts that contain every character of the brand name |
| `logo_write_concept` | Saves one SVG file of a concept |
| `logo_render_preview` | Renders the concepts and returns them as images |
| `logo_finalize` | Produces SVG, PNG and favicon files for the chosen concept |
| `logo_usage` | Token usage and plan limits (Claude Code only) |
| `logo_open_studio` | Opens the desktop app |

## Project layout

```
DESIGN_GUIDE.md        how to design a logo here; served to every model by logo_guidelines
SKILL.md               wrapper that makes this a Claude Code skill
scripts/
  studio_app.py        the desktop window
  studio.py            its local backend
  mcp_server.py        the MCP server (standard library only)
  runner.py            optional: starts a command-line agent from the app
  preview.py render.py export.py fonts.py   rendering, export, fonts
  i18n.py              reads studio/lang.json
  usage.py statusline.py   optional Claude Code usage panel
studio/
  window.html          the window's interface
  lang.json            every user-facing text, in every language
  mockups/             photos used for the mockups, with CREDITS.md
tests/smoke.py         quick check, no window or AI needed
```

## Languages

Every text the app shows is in `studio/lang.json`. To add a language, add it
under `languages` and add a block under `strings`; keys you leave out fall back
to English. `python3 tests/smoke.py` checks that the blocks have the same keys.

## Privacy and security

- Everything stays on your computer. The app makes no network requests; the
  only things that leave the machine are whatever your AI app sends to its own
  model.
- The app's backend listens on `127.0.0.1` on a random port and only answers
  the app's own window, which holds a key generated at each launch. It cannot
  be opened from a browser.
- SVG files saved through the MCP server are checked: no scripts, event
  handlers, embedded images or external references.
- The optional usage panel reads Claude Code's local session files to count
  tokens. It is hidden when there is nothing to show.
- When the app starts Claude Code, it gives it the `logo-studio` tools and
  nothing else: no shell, no file tools, no other MCP servers.
- "Another command-line agent" runs the command you type in Settings with your
  user's permissions. Only enter commands you trust.

## Development

```sh
python3 tests/smoke.py
"$HOME/Library/Application Support/LogoStudio/venv/bin/python" scripts/studio_app.py --selftest /tmp/logo-studio-check
```

The second command opens the real window, visits its pages, and saves pictures
and a report of what is on screen.

## Credits and license

Code: [MIT](LICENSE). Mockup photos: CC0, credited in
[`studio/mockups/CREDITS.md`](studio/mockups/CREDITS.md).

Logos are designed with fonts installed on your computer. Check a font's
license before using a logo commercially, and run a trademark search: simple
geometric marks can resemble existing ones by coincidence.
