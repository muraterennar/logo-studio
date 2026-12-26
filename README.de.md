# Logo Studio

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo.svg" alt="Logo Studio" width="340">
  </picture>
</p>

[English](README.md) | [Türkçe](README.tr.md) | **Deutsch**

Eine Desktop-App und ein MCP-Server, um Logos mit dem KI-Modell zu entwerfen,
das Sie ohnehin verwenden. Sie füllen ein Briefing aus; eine KI zeichnet
mehrere Konzepte als sauberes SVG, prüft ihre eigenen Entwürfe, und Sie sehen
sich die Logos auf echten Oberflächen an, bevor Sie die Enddateien exportieren.
Kein Bildmodell, kein API-Schlüssel, kein eigener Cloud-Dienst.

![Ein Konzept in Logo Studio: das Logo auf hellem Grund, in kleinen Größen, auf Visitenkarte und Kappe](docs/concept.png)

Das Logo oben, das eigene Logo der App, wurde mit Logo Studio entworfen.

## Was es kann

- **Briefing-Formular.** Markenname, Tätigkeit, Logo-Arten, Stil, Wirkung,
  Farbe, Schrift, gewünschte Ideen und Dinge, die zu vermeiden sind.
- **Jede KI über MCP.** Der MCP-Server `logo-studio` gibt einem verbundenen
  Modell alles, was es braucht: das Briefing, einen Gestaltungsleitfaden sowie
  Werkzeuge zum Speichern von SVG-Dateien, zum Rendern und Prüfen und zum
  Erstellen der Enddateien. Er funktioniert mit jeder App, die MCP unterstützt,
  und ist an keinen Anbieter gebunden.
- **Prüfen, wo Logos leben.** Jedes Konzept wird auf hellem, dunklem,
  Markenfarben- und einfarbigem Grund gezeigt, in 64/32/16 px sowie auf
  Visitenkarte, Kappe, T-Shirt und Avatar.
- **Feedback-Runden.** Favorit markieren, Notizen je Konzept schreiben, eine
  neue Runde oder die Enddateien anfordern.
- **Enddateien.** SVG mit in Pfade umgewandeltem Text, transparente PNGs und
  ein Favicon-Set (`favicon.ico`, `favicon.svg`, 16/32/192/512 px, Apple Touch
  Icon).
- **Drei Sprachen.** Englisch, Türkisch und Deutsch aus einer einzigen
  Sprachdatei.

![Mockups: Visitenkarte, Kappe, T-Shirt und Avatar](docs/mockups.png)

## So funktioniert es

```
 Logo Studio app  ──  writes brief.json / feedback.json  ──►  ~/logos/<project>/
        ▲                                                          │
        │ shows the files as they appear                            ▼
        └────────────  concepts/*.svg, final/*  ◄──  AI model, through the MCP tools
```

Logos sind von Hand geschriebenes SVG. Das eignet sich für geometrische,
minimalistische, Monogramm-, Emblem- und Wortmarken-Logos, nicht für
Maskottchen, 3D oder malerische Illustrationen.

## Voraussetzungen

- macOS oder Windows. Die Desktop-App nutzt die Webansicht des Systems über
  [pywebview](https://pywebview.flowrl.com/). Die Windows-Unterstützung ist neu
  und wurde noch nicht auf einem Windows-Rechner getestet; MCP-Server und
  Skripte laufen auch unter Linux.
- Python 3.9 oder neuer
- Ein Chromium-basierter Browser (Chrome, Chromium, Brave, Edge) oder
  `rsvg-convert`, `resvg` bzw. `cairosvg` zum Rendern von Vorschauen und PNGs
- `fontTools` (`pip install fonttools`) zum Auflisten von Schriften und zum
  Umwandeln von Text in Pfade
- Eine KI-App mit MCP-Unterstützung

## Installation

```sh
git clone https://github.com/muraterennar/logo-studio.git
cd logo-studio
python3 scripts/install_desktop.py
```

Das Installationsskript legt im Datenordner der App eine eigene
Python-Umgebung (pywebview, fontTools) an und erstellt unter macOS die App
"Logo Studio" in `~/Applications` bzw. unter Windows eine Verknüpfung
"Logo Studio" auf dem Desktop und im Startmenü (dort mit
`py scripts\install_desktop.py` ausführen). Die App läuft aus dem geklonten
Ordner; behalten Sie ihn.

Um es zusätzlich als Claude-Code-Skill zu nutzen, klonen Sie das Repository
nach `~/.claude/skills/logo`.

## Eine KI verbinden

Auf der Seite "KI verbinden" der App stehen diese Blöcke zum Kopieren bereit.

Die meisten Apps (Claude Desktop, Cursor, Gemini CLI, LM Studio und andere)
lesen eine JSON-Einstellungsdatei mit einem Abschnitt `mcpServers`:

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

## Verwendung

1. Logo Studio öffnen und ein Briefing ausfüllen.
2. Die KI arbeiten lassen. In den Einstellungen legt "Wer zeichnet die Logos?"
   fest, was die Schaltflächen der App tun:
   - **Eine beliebige über MCP verbundene KI-App.** Sagen Sie dieser App
     einmal: *"Höre auf Logo Studio und erledige die Arbeit, die ich aus der
     App sende."* Danach genügt die Schaltfläche in Logo Studio. (Ein
     MCP-Server kann eine App nicht von selbst wecken; deshalb muss die App
     zuhören.)
   - **Claude Code, von hier gestartet.** Die Schaltfläche startet Claude Code
     im Hintergrund, beschränkt auf die Werkzeuge von `logo-studio`.
   - **Ein anderer Kommandozeilen-Agent.** Die Schaltfläche führt einen von
     Ihnen eingegebenen Befehl aus.

   Sie können eine verbundene App auch einfach bitten: *"Erledige die
   ausstehende Arbeit in Logo Studio."*
3. Konzepte prüfen, Favorit wählen, Notizen schreiben und eine neue Runde oder
   die Enddateien anfordern. Sie landen in `~/logos/<projekt>/final/`.
4. Ein nicht mehr benötigtes Projekt lässt sich auf seiner Seite löschen. Es
   wird in den Papierkorb gelegt, nicht endgültig gelöscht.

![Das Briefing-Formular](docs/brief.png)

## MCP-Werkzeuge

| Werkzeug | Funktion |
|---|---|
| `logo_guidelines` | Liefert den Gestaltungsleitfaden; vor dem Entwerfen lesen |
| `logo_wait_for_work` | Wartet, bis in der App eine Schaltfläche gedrückt wird, und liefert dann den Auftrag |
| `logo_next_task` | Listet die ausstehende Arbeit auf |
| `logo_list_projects` | Listet Projekte und ihren Stand auf |
| `logo_get_project` | Briefing, Feedback, Dateien und nächster Schritt eines Projekts |
| `logo_save_brief` | Legt ein Projekt an oder aktualisiert das Briefing |
| `logo_list_fonts` | Installierte Schriften, die alle Zeichen des Markennamens enthalten |
| `logo_write_concept` | Speichert eine SVG-Datei eines Konzepts |
| `logo_render_preview` | Rendert die Konzepte und gibt sie als Bilder zurück |
| `logo_finalize` | Erstellt SVG-, PNG- und Favicon-Dateien für das gewählte Konzept |
| `logo_usage` | Token-Verbrauch und Plan-Limits (nur Claude Code) |
| `logo_open_studio` | Öffnet die Desktop-App |

## Projektaufbau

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

## Sprachen

Jeder Text, den die App zeigt, steht in `studio/lang.json`. Um eine Sprache
hinzuzufügen, tragen Sie sie unter `languages` ein und ergänzen einen Block
unter `strings`; fehlende Schlüssel fallen auf Englisch zurück.
`python3 tests/smoke.py` prüft, dass alle Blöcke dieselben Schlüssel haben.

## Datenschutz und Sicherheit

- Alles bleibt auf Ihrem Computer. Die App stellt keine Netzwerkanfragen; den
  Rechner verlässt nur, was Ihre KI-App an ihr eigenes Modell sendet.
- Das Backend der App lauscht auf `127.0.0.1` an einem zufälligen Port und
  antwortet nur dem eigenen Fenster, das einen bei jedem Start erzeugten
  Schlüssel besitzt. Es lässt sich nicht im Browser öffnen.
- Über den MCP-Server gespeicherte SVG-Dateien werden geprüft: keine Skripte,
  Event-Handler, eingebetteten Bilder oder externen Verweise.
- Die optionale Nutzungsanzeige liest die lokalen Sitzungsdateien von Claude
  Code, um Token zu zählen. Sie wird ausgeblendet, wenn es nichts anzuzeigen
  gibt.
- Startet die App Claude Code, erhält es nur die Werkzeuge von `logo-studio`:
  keine Shell, keine Dateiwerkzeuge, keine anderen MCP-Server.
- "Ein anderer Kommandozeilen-Agent" führt den in den Einstellungen
  eingegebenen Befehl mit Ihren Benutzerrechten aus. Geben Sie nur Befehle ein,
  denen Sie vertrauen.

## Entwicklung

```sh
python3 tests/smoke.py
"$HOME/Library/Application Support/LogoStudio/venv/bin/python" scripts/studio_app.py --selftest /tmp/logo-studio-check
```

Der zweite Befehl öffnet das echte Fenster, besucht dessen Seiten und speichert
Bilder sowie einen Bericht darüber, was zu sehen ist.

## Quellen und Lizenz

Code: [MIT](LICENSE). Mockup-Fotos: CC0, aufgeführt in
[`studio/mockups/CREDITS.md`](studio/mockups/CREDITS.md).

Logos werden mit Schriften entworfen, die auf Ihrem Computer installiert sind.
Prüfen Sie vor einer kommerziellen Nutzung die Lizenz der Schrift und führen
Sie eine Markenrecherche durch: Einfache geometrische Zeichen können
bestehenden Marken zufällig ähneln.
