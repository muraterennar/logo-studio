# Changelog

## 0.1.2 - 2026-12-26

- Projects can be deleted from their page. A deleted project is moved to the
  Trash (macOS) or to a hidden `.trash` folder next to the projects, never
  erased; a project with a generation in progress cannot be deleted.

## 0.1.1 - 2026-12-26

- The app has its own logo, designed with Logo Studio itself, as its icon.
- macOS: the app now appears under its own icon and name everywhere (Dock,
  Mission Control, app switcher) instead of Python's.
- Windows: installer that creates Desktop and Start menu shortcuts, app icon on
  the window and taskbar, and application data in `%APPDATA%`. Not yet tested
  on a Windows machine.
- When the app starts Claude Code, it now gets the `logo-studio` tools and
  nothing else.
- Business-card mockup shows a full card layout with sample contact lines.
- Stricter checks on SVG files and tool arguments; README in Turkish and German.

## 0.1.0 - 2026-12-26

First public release.

- Desktop app (macOS) for writing logo briefs and reviewing concepts on light,
  dark, brand-color and one-color backgrounds, at small sizes, and on a
  business card, a cap, a T-shirt and an avatar.
- MCP server (`logo-studio`) with 12 tools, so any AI model that speaks MCP can
  read briefs, draw and save SVG concepts, check its own renders and produce
  final files.
- Buttons in the app can send work to an AI app that is listening, start Claude
  Code, or run another command-line agent.
- Model-independent design guide (`DESIGN_GUIDE.md`).
- Final export: SVG with text converted to paths, transparent PNGs, favicon set.
- Interface in English, Turkish and German from a single language file.
