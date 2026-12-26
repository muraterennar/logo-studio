---
name: logo
description: Design logos as hand-written SVG, with no image model or API key - several distinct concepts (icon, wordmark, icon+name lockup), a local side-by-side preview page on light/dark/brand backgrounds, then export of the chosen one as SVG, PNG and a favicon set. Use this whenever the user wants a logo, brand mark, monogram, emblem, app icon or favicon made, redrawn, refined or exported, including casual or Turkish phrasing such as "logo yap", "logo tasarla", "logo oluştur", "amblem", "marka logosu", "favicon çıkar", and when they ask for a "logo generator" that runs locally or for free.
---

# Logo

Design a logo by writing SVG directly: no image model, no API key. The design
method lives in one place, `DESIGN_GUIDE.md` next to this file, and is the same
for every assistant (the `logo-studio` MCP server hands it to any model through
`logo_guidelines`). **Read `DESIGN_GUIDE.md` before designing.** This file only
says how to carry out its steps here, with the scripts or the MCP tools.

Write to the user in their language. Every text the app shows lives in
`studio/lang.json` (English, Turkish, German; English is the default); add or
change wording there, never in code.

The scripts are in `scripts/`. They need Python 3 and a Chromium-family browser
(or rsvg-convert / resvg / cairosvg) for rendering; `fonts.py` also needs the
`fontTools` package.

## Logo Studio

Logo Studio is the desktop app ("Logo Studio" in `~/Applications`;
`scripts/install_desktop.py` installs it). It is a desktop app only: there is
no browser version, and its backend refuses anything but its own window. To
check a change to the app, run `studio_app.py --selftest <dir>` with the app's
own Python, which photographs the real window.

The app does not depend on any particular AI. The drawing is done by whatever
assistant is connected to the `logo-studio` MCP server (`scripts/mcp_server.py`),
and a setting decides what the app's buttons do: send the work to an AI app
that is listening (it called `logo_wait_for_work`), start Claude Code in the
background, or run another command-line agent (`scripts/runner.py`). All three
give the same instruction, which works through the `logo_` tools. If you are
asked to "listen to Logo Studio", call `logo_wait_for_work` in a loop.

## Where the work is

Projects live in `~/logos/<slug>/`; the app reads that folder, so write there.

```
~/logos/acme/
  brief.json     the user's choices (written by the app or logo_save_brief)
  feedback.json  favorite, notes and requested action (written by the app)
  concepts/      01-icon.svg  01-lockup.svg  01-icon-ondark.svg ...
  shots/         one PNG per concept, for you to look at (generated)
  final/         exports of the chosen logo
```

What to do, from the files (`logo_get_project` reports the same in its `next`
field):

- No `concepts/` yet: design from `brief.json`.
- `feedback.json` is newer than the concepts and its `action` is `"refine"`:
  apply it. `favorite` is the preferred concept number, `notes` has a note per
  concept, `general` applies to all.
- `action` is `"finalize"`: produce the final files for `favorite`.
- `brief.json` is newer than the concepts: the brief changed; redesign.

With no project yet, ask only for what is missing and matters (the brand name
is the one thing you must never guess), then create the project with
`logo_save_brief` or by writing `brief.json`.

## Doing the guide's steps

| Step in the guide | With MCP tools | With scripts |
|---|---|---|
| Check fonts (section 4) | `logo_list_fonts` | `python3 scripts/fonts.py list "avenir" --text "Brand Name"` |
| Save a file (section 6) | `logo_write_concept` | write `concepts/NN-variant.svg` |
| Render and look (section 7) | `logo_render_preview` | `python3 scripts/preview.py ~/logos/<slug> --shots`, then read `shots/NN.png` |
| Final files (section 9) | `logo_finalize` | `fonts.py outline`, then `export.py` (below) |

Both routes write the same files; use whichever your session has.

```
python3 scripts/fonts.py outline concepts/02-lockup.svg -o final/acme-lockup.svg \
    --font "/System/Library/Fonts/Avenir Next.ttc#0"
python3 scripts/export.py final/acme-lockup.svg --out final --sizes 512,1024,2048
python3 scripts/export.py final/acme-icon.svg   --out final --favicon --bg "#ffffff"
```

`fonts.py outline` exits with status 2 and prints a warning when a character is
missing from the font or something could not be converted; resolve it rather
than ship the file. If `fontTools` is not installed, ask before installing it;
without it, deliver the SVG with live text and say that it depends on the font.

The user reviews the concepts in the Logo Studio app (`open -a "Logo Studio"`):
do not open a browser. When you are done, tell them what the guide's section 10
asks for and what to do next in the app.
