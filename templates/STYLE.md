# Style guide for printed compliance documents

This guide is the whole brief for the HTML templates in `templates/`. A future agent can build or change a template from this file alone. It assumes no web-design knowledge and no network access.

The documents are printed, signed off by a person and filed. They are working papers for an audit file, not web pages. Design for the printed A4 page first and the screen second.

## 1. Page

- Paper is A4, portrait. Declare it: `@page { size: A4; margin: 20mm 16mm 22mm; }`. The text block is then 178 mm wide.
- Page header and footer go in `@page` margin boxes, not in the body:
  - top left: document title and reference; top right: organisation name;
  - bottom left: release state (for example `DRAFT, not released`); bottom right: `Page N of M` with `counter(page)` and `counter(pages)`.
  - The first page has no top boxes, because the masthead already carries the same information.
- Margin boxes need a renderer that supports them (Chrome or Edge 131 and later, WeasyPrint). Without support the body still reads correctly; only the running header and page numbers are lost.
- Table headers repeat on every page (`thead { display: table-header-group }`). A table row never splits across pages (`tr { break-inside: avoid }`). Headings stay with the content that follows (`break-after: avoid`).
- On screen, show the document as a column of 178 mm so what you see is close to what prints. No other screen styling.

## 2. Fonts: system stack only

- No network fonts, no `@font-face`, no `@import`, no font files in the repo. The printed result must be the same in an office with no internet.
- Sans stack (default and brand-selectable): `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Helvetica, Arial, "Noto Sans", "Liberation Sans", "DejaVu Sans", sans-serif`.
- Mono stack (identifiers, hashes, file names only): `ui-monospace, "SF Mono", Menlo, Consolas, "Cascadia Mono", "Liberation Mono", "DejaVu Sans Mono", "Courier New", monospace`.
- Serif families (`Georgia`, `"Times New Roman"`, `Cambria`, `"Liberation Serif"`, `"Noto Serif"`, `"DejaVu Serif"`, `serif`) are allowed if a brand file asks for them. Anything else is rejected by `core/scripts/check_html.py`.
- No images except an optional logo, inlined as a `data:` URI. No icon fonts, no external icons, no JavaScript, no `<link>`, no `<iframe>`.

## 3. Type scale

| Use | Size | Weight | Notes |
|---|---|---|---|
| Document title (h1) | 18pt | 650 | one per document, line-height 1.2 |
| Section heading (h2) | 12pt | 650 | sentence case, hairline above |
| Sub-heading (h3) | 10pt | 650 | only when a section has parts |
| Body | 10pt | 400 | line-height 1.4 |
| Table text, captions, notes | 9pt | 400 | never smaller; the checker warns below 9pt |

- Numbers, dates, identifiers and counts use tabular numerals: `font-variant-numeric: tabular-nums`. Columns of figures then align by digit.
- Hashes, file paths and codes use the mono stack at 9pt with `overflow-wrap: anywhere`.
- Left-aligned text only. No justified text, no centred blocks, no all-caps paragraphs. Short labels (status words, column heads) may be upper case.
- Sentence case for every heading. Headings say what the section holds ("Documents in this file"), not what it promises.

## 4. Colour

- Ink `#14181d` on white paper. Muted text `#4a5360` (contrast against white is above 7:1). Rules `#6b7480`.
- One accent colour, set in the brand file, used for the title rule, links and the VERIFIED label. Default `#1f3a5f`.
- One alert colour, fixed by the base style (`#8a1c1c`), used only for the MISSING label and overdue marks. A brand file cannot change it.
- Text and its background must reach WCAG AA: 4.5:1 for text under 18pt (or under 14pt bold). The renderer rejects an accent below 4.5:1 against white.
- The page must still read on a black-and-white printer. Never carry meaning by colour alone: every colour cue also has a word or a line style. Backgrounds are white; no tints, no fills behind text.

## 5. Layout: hairlines and dense tables

- Structure comes from alignment, whitespace and hairline rules (0.5pt), not from boxes. Tables are the main device: header row with a 1pt bottom rule, rows separated by hairlines, no vertical rules, no zebra stripes.
- Left edge of every block is the same line. Labels sit above or to the left of values and align across rows.
- Document control (reference, date prepared, prepared by, release state) is a definition list laid out as one row of four columns under the title. Other label and value pairs use a two-column grid.
- Space is spent between sections (6 to 8 mm) and not inside tables. Rows have 1.2 mm vertical padding.
- No cards, no shadows, no rounded corners, no icons, no decorative rules or ornaments. Border radius is 0.

## 6. Status block

Every fact or document carries one of three states, and the label is always written out:

| State | Meaning | Line style (survives black and white) |
|---|---|---|
| `VERIFIED` | A named person checked the primary source on the date shown. | solid 1pt box, accent colour |
| `INFERRED` | Derived by the preparer. No person has checked it. | dashed 1pt box, ink colour |
| `MISSING` | No source yet. It has an owner and next step in the open-items report. | double 2.5pt box, alert colour |

- Registers that show states open with a small table of the three states, their meaning and their counts. The counts are computed by `render_template.py` from the rows, never typed by hand.
- A `VERIFIED` row must show source, locator, date and the checker's name. The renderer refuses to print `VERIFIED` without them.
- Never show an inferred value in the same style as a verified one.

## 7. Semantic HTML

- `<html lang="en">` (or the document language), `<meta charset="utf-8">`, a `<title>` that matches the h1 plus the reference.
- One `<h1>`. Headings in order, never skipping a level (h1, h2, h3).
- Landmarks: `<header>` for the masthead, `<main>` for the content, `<section>` with a heading for each part, `<footer>` for the end mark.
- Every table has a `<caption>`, a `<thead>` and `<th scope="col">` cells; a row identifier cell is `<th scope="row">`. Use tables for tabular data only. Key-value blocks are `<dl>`.
- Links are plain `<a href="https://...">` to official sources, and the URL is also written out as text because a printed link cannot be clicked.
- Images have `alt` text. The only image is the optional logo.
- Placeholders are written `{{name}}`. Text for people uses plain words and no placeholders inside words.

## 8. Banned: signs of generated filler

The checker (`check_html.py`) rejects the first four; reviewers reject the rest.

- gradients of any kind; glass or blurred "cards" (`backdrop-filter`);
- emoji and pictogram characters used as icons;
- `lorem ipsum` or any dummy text;
- decorative eyebrow labels above headings (small upper-case tags that decorate rather than inform);
- three equal feature cards in a row; stat tiles; badges with rounded pills;
- centred-everything layouts; hero blocks; oversized numbers;
- inflated headlines ("Powerful, seamless compliance"); marketing adjectives anywhere;
- promises in the text ("will follow", "in preparation"). Say what exists, or say concretely what is missing.
- legal conclusions, application dates, thresholds or scope verdicts. Templates carry structure only; facts come from `facts.csv` with sources.

## 9. Theme

`templates/brand.example.yaml` holds the only theme inputs, in the restricted YAML subset of `docs/DESIGN.md`:

| Key | Meaning |
|---|---|
| `organisation_name` | Printed in the masthead and the page header. |
| `accent_colour` | Hex colour `#RRGGBB`, at least 4.5:1 against white. |
| `font_stack` | List of font families from section 2. |
| `logo_path` | Optional. PNG, JPEG or SVG up to 200 KB, resolved next to the brand file and inlined. |

v0.1 ships one neutral theme. Nothing else (sizes, spacing, rules) is themable.

## 10. Before you hand over a document

1. `python core/scripts/render_template.py ...` exits 0 (nothing unfilled, nothing unknown).
2. `python core/scripts/check_html.py --filled FILE.html` shows no FAIL and no WARN.
3. Print to PDF at A4 and look at every page: nothing clipped, no stranded heading, no row split, no page with one line.
4. Print one page in greyscale and confirm the three states can still be told apart.
