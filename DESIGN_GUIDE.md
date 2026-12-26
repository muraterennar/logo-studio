# Logo design guide

How to design a logo for a Logo Studio project. It is written for whoever does
the drawing: any AI model, or a person. It does not depend on a particular
assistant or tool; where it says "render and look", use whatever your
environment gives you for that (the `logo_render_preview` tool, or the
`preview.py` script).

A logo here is hand-written SVG: clean vector geometry that you construct. That
suits geometric, minimal, monogram, badge and wordmark logos. It does not suit
mascots, 3D or painterly illustration; if the brief asks for one of those, make
a simplified geometric take on the idea and say that you did.

## What a finished job looks like

Judge your own work against these before you call it done. They are the
difference between "some shapes next to a name" and a logo.

1. **It answers the brief.** Every explicit requirement is met, and you can
   point to where (section 1).
2. **Each concept is one idea** that can be said in a sentence and that has
   something to do with this brand's name or what it does.
3. **The concepts differ in idea**, not just in color or font.
4. **The icon survives at 16 pixels and in one flat color.**
5. **The construction is clean:** few shapes, aligned, consistent, nothing
   accidental.
6. **The name is spelled exactly as given**, in a font that exists on the
   machine, with every character rendered.
7. **You looked at a render** of every file, on light and on dark, and fixed
   what you saw.

## 1. Read the brief as a list of requirements

Before drawing, write down what the brief obliges you to do. Treat the user's
own words (`symbol_idea`, `avoid`, `notes`, `about`) as stronger than the
checkbox choices: when they conflict, the words win.

| Field | What it obliges |
|---|---|
| `name` | Use it letter for letter, including capitals, spaces and diacritics. Never "improve" the spelling. |
| `tagline` | Optional small line in the lockup only if it fits cleanly; never in the icon. |
| `about` | Source of ideas (section 2) and of tone. |
| `types` | Draw exactly these variants for every concept: `lockup` (icon + name), `icon` (square mark), `wordmark` (name only), `monogram` (initials as a mark), `emblem` (name inside a bordered shape). Always add an `icon` when a mark exists, because small sizes and avatars use it. |
| `styles` | See the table below. All chosen styles must be visible in the result. |
| `feelings` | See the table below. |
| `detail` | `simple`: 1-3 shapes in the icon. `balanced`: up to about 5. `detailed`: more is allowed, but the 16 px rule still holds. |
| `color_mode` | `pick`: `primary` is the dominant color of every concept, exactly that hex; `secondary`, if given, is the only other color besides a neutral. `auto`: you choose (section 5) and say why. |
| `font_mood`, `letter_case` | Constrain the type (section 4). `auto` means your call. |
| `symbol_idea` | At least half of the concepts must use it. The others may explore. |
| `avoid` | A hard limit on every concept. |
| `concepts` | How many concepts to deliver. |

What the style choices mean in shapes:

| Style | Do | Don't |
|---|---|---|
| `minimal` | Two or three shapes, large empty areas, one weight | Outlines around everything, decoration |
| `geometric` | Circles, squares, 30/45/60/90 degree angles, visible construction | Freehand curves |
| `modern` | Even stroke weight, open counters, rounded or cut terminals, sans type | Serifs, textures |
| `elegant` | Thin-to-medium strokes with contrast, generous spacing, serif or refined sans, restraint | Heavy blocks, bright multi-color |
| `friendly` | Rounded corners everywhere (one radius), soft shapes, lowercase works well | Sharp points, tight spacing |
| `bold` | Heavy masses, tight shapes, strong silhouette, heavy type | Hairlines, pale colors |
| `retro` | Badge or seal structure, banners, concentric rings, slab or script-like type | Gradients, glassy effects |
| `playful` | One deliberate irregularity: a tilt, a bounce, an unexpected cut | Random chaos; more than one trick |

What the feelings mean:

| Feeling | Levers |
|---|---|
| `trust`, `serious` | Symmetry, horizontal stability, closed shapes, medium-to-heavy weight, restrained color |
| `energy`, `fun` | Diagonals, asymmetry, forward lean, saturated color |
| `calm`, `natural` | Curves, open space, lower contrast, organic silhouettes built from arcs |
| `premium` | Fewer elements, finer lines, more space, dark or muted color, careful type |
| `innovative` | An unexpected construction or negative-space idea; avoid stock tech clichés |

## 2. Find ideas before shapes

Weak logos start from a shape; good ones start from an idea. Spend real effort
here: list more ideas than you need, then keep the most different ones.

Three places to look:

- **The name.** Its first letter, a pair of letters that can share a stroke,
  a letter that can turn into an object, what the word means, a shape hidden
  in a letter's negative space.
- **What the brand does.** The object it makes or uses, the action it performs,
  the result for its customer.
- **An abstract quality.** Movement, connection, growth, protection, precision,
  expressed as structure rather than as a picture.

The strongest ideas combine two of these: a letter that is also the product, a
shape that reads as both the initial and the action.

Avoid the first thing everyone draws unless the brief asks for it: a light bulb
for ideas, a globe for international, a generic swoosh, a gear for tech, a
checkmark for done, a leaf for anything green. If you use a common symbol, do
something to it that only this brand would.

Give every concept a short name and one sentence that states the idea. If you
cannot write the sentence, the concept is not ready. Never imitate an existing
company's logo, even when asked for "something like X": take the quality the
user likes and make an original mark.

## 3. Build the mark

Work on a 256 by 256 grid for the icon (`viewBox="0 0 256 256"`).

- **Start from primitives.** Circles, rectangles with rounded corners, arcs,
  straight lines at clean angles. Derive complex shapes by combining these, not
  by guessing bezier points.
- **Use round numbers and repeat them.** One corner radius, one stroke width,
  one gap size across the mark. Coordinates on whole numbers, preferably
  multiples of 4 or 8. Repetition is what makes a mark look designed.
- **Mind the minimums.** No stroke, gap or detail smaller than about 8% of the
  box (20 units). At 16 px, anything thinner disappears and any smaller gap
  fills in.
- **Fill the box sensibly.** The mark should occupy about 75-85% of the box,
  centered by eye: a shape with a tail, a handle or a heavy side looks
  off-center when its bounding box is centered, so shift it.
- **Prefer one solid silhouette.** A mark that reads as a single filled shape
  with a few cuts is stronger at small sizes than an outline drawing.
- **Negative space is a tool.** A cut-out that forms a second meaning is worth
  more than an added shape.
- **Transparent background.** Add a background shape only when it is the logo
  (a badge, an app-icon tile). The mark gets tested on several backgrounds.
- **No effects.** No `filter`, blur, shadow, raster image, script or external
  reference. A gradient only if the style asks for it, with a unique `id`
  prefix per file, and the mark must still work when flattened to one color.

A small example of the level of construction expected: a mark for a coffee
brand, a cup seen from above whose handle is the only asymmetry.

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
  <title>Cup ring</title>
  <desc>A cup seen from above: the ring is the cup, the half disc the coffee, the notch the handle.</desc>
  <circle cx="116" cy="128" r="80" fill="none" stroke="#7A3E1D" stroke-width="24"/>
  <path d="M68 128a48 48 0 0 1 96 0z" fill="#7A3E1D"/>
  <path d="M204 96a32 32 0 0 1 0 64" fill="none" stroke="#7A3E1D" stroke-width="24" stroke-linecap="round"/>
</svg>
```

Three elements, one stroke width, one color, whole numbers, and it still reads
as a cup at 16 px.

Mistakes that written-by-hand SVG is prone to; check for each:

- A path that does not close, or closes across the shape, leaving a stray edge.
- Wrong arc flags (`a rx ry rot large-arc sweep x y`): the arc bulges the
  wrong way or takes the long way round. Render and look.
- Shapes outside the viewBox, or text running past its edge.
- Two shapes meant to touch that leave a hairline gap, or meant to be separate
  that merge into a blob at small size.
- Stroke widths or radii that differ by accident (22 here, 24 there).
- An element centered by its numbers that looks off-center.

## 4. Set the name

- **Use only fonts installed on the machine**, and check that the font has
  every character of the name (ğ, ş, ı, İ, ç, ö, ü, ä, ß, é are common
  failures). A missing font is silently replaced and the result is not what
  you designed.
- **Avoid operating-system interface fonts** (San Francisco, Segoe UI): their
  licenses tie them to the platform's own interfaces. Open-licensed fonts are
  safest; for others, tell the user to check the license before commercial use.
- **Match the font to the brief:** `sans` a clean grotesque or humanist sans;
  `geometric` a font built on circles (Futura-like); `serif` for classic or
  premium; `rounded` for friendly; `condensed` for long names or a bold stance.
- **Match the weight to the mark.** The stems of the letters should be close
  to the stroke weight of the icon, so the two look like one object.
- **Space it.** All-caps names need extra letter-spacing (about 0.04-0.1em);
  lowercase and mixed case usually need none, or slightly negative for heavy
  weights.
- **Lockup proportions.** Cap height about half the icon height. Gap between
  icon and name about a third of the icon width. Align the name to the icon's
  visual middle, not to its top or bottom.
- **A wordmark needs one idea too:** a single modified letter, a ligature, a
  cut, a custom spacing. One change, not several.
- **Write text so it can be turned into paths later:** one `<text>` element per
  line, placed with `x` and `y` on the baseline, with `font-family`,
  `font-size`, `font-weight` and optional `letter-spacing` and `text-anchor`.
  No `<tspan>` positioning and no `dominant-baseline`.
- **You cannot know how wide text is from the source.** Estimate the viewBox,
  render, and correct it until the name sits inside with even padding.

## 5. Color

- One brand color, one neutral (near-black or near-white), at most one accent.
- If you choose the color: pick it for the brand's field and feeling, and avoid
  the most generic choice when a more specific one fits. Say why in a sentence.
- Check contrast: the mark against its background at least 3:1, the name at
  least 4.5:1.
- If the main version is dark on light, make an `-ondark` version of each file
  with lighter colors for dark backgrounds, rather than hoping the same colors
  work. Keep the hue; change lightness.

## 6. Files

- One file per variant per concept: `NN-icon.svg`, `NN-lockup.svg`,
  `NN-wordmark.svg` (also `monogram`, `emblem`), where `NN` is the concept
  number (`01`, `02`, ...). An `-ondark` file replaces its sibling on dark
  backgrounds.
- `viewBox` only, no fixed `width`/`height`. Icons `0 0 256 256`. Lockups and
  wordmarks: a tight box around the artwork with a little padding.
- The same mark, at the same proportions, in the icon and in the lockup. Copy
  the icon's shapes into the lockup; do not redraw them.
- Put the concept's short name in `<title>` and its one-sentence idea in
  `<desc>` of the icon, in the user's language.

## 7. Review before you show anything

Render every file and look at the pictures. Do this at least twice: once to
find problems, once to confirm they are gone. Most first drafts have at least
one.

Look for:

- Text cut off at the edge, or a viewBox with dead space on one side.
- A mark that disappears on dark (add or fix the `-ondark` file), or as a
  white knockout on the brand color.
- The 16 px and 32 px icons: is the idea still readable, or is it a blob?
- The one-color version: does the mark still make sense?
- Lopsided weight, near-touching shapes, uneven gaps, icon and name that look
  like they belong to different logos.
- A fallback font: letters that look like a generic serif or sans instead of
  the font you named.
- Any item from the mistakes list in section 3.

Then check the brief again, requirement by requirement, from your list in
section 1: for each one, where in the design is it met? If a requirement is not
met, fix the design; do not explain it away. A concept you cannot get to work
is better replaced than shown.

## 8. Feedback rounds

When the user leaves feedback: change what they asked to change and keep what
they said they liked. Edit the concept in place and keep its number, so they
can follow. A favorite stays recognisably the same mark unless they ask for a
new direction; alternatives they want to compare get new numbers. Read notes
literally first ("use the icon as the letter M") before interpreting them.
Review again after every change (section 7): small edits often break the small
sizes or the dark version.

## 9. Final files

When the user picks a concept:

1. Turn the name into paths in every file of that concept, with the font file
   you designed with, so the SVG no longer depends on the font. A missing glyph
   or an unconverted element is an error to fix, not to ship.
2. Export transparent PNGs of each variant and a favicon set from the icon.
3. Render one exported file and confirm it matches what the user approved.

## 10. What to tell the user

In their language: one sentence per concept saying what the idea is, the
choices you made where the brief left them to you, and any honest weak point
you could not solve (for example "at 16 px the three leaves merge"). For
commercial use, add that simple geometric marks can resemble existing
trademarks by coincidence, so a trademark search is worth doing, and that the
font's license should be checked.
