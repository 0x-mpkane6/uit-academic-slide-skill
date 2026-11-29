# Style spec

Exact numbers behind the baseline. `scripts/uitslides/theme.py` is the source of
truth; this file explains the intent so a human (or an agent) can reason about a
deck that looks wrong.

## Tokens

| Token | Value | Used for |
| --- | --- | --- |
| `FONT_NAME` | `Arial` | every run, everywhere |
| `C_TITLE` | `#236BB6` | slide titles, section numbers, KPI values, headings in two-column slides |
| `C_TEXT` | `#000000` | all body copy, and the cover (black on the frosted panel) |
| `C_MUTED` | `#595959` | captions and footnotes |
| `C_RULE` | `#236BB6` | accent rule under titles, quote bar |
| `C_LINE` | `#D0D7DE` | table grid, stat-card border |
| `C_TINT` | `#EEF4FB` | table header fill |
| `C_WHITE` | `#FFFFFF` | slide background, card fill, the frosted cover panel |
| `C_BAR` | `#333333` | the dark bottom bar on every content slide |
| `C_ORANGE` | `#D86A1C` | the short English section tag above the title |

Blue = "this is structure" (titles, numbers), black = "this is substance",
orange = the one-line English roadmap, dark grey = the frame (bottom bar).
Nothing else is allowed except grey line art. If a deck needs more colour, it
needs more slides, not more palette entries.

## Geometry — 16:9 (default)

Canvas 13.333 × 7.5 in.

| Element | Position (in) |
| --- | --- |
| Left/right margin | 0.85 |
| Content width | 11.633 |
| Header tag | top 0.18, height 0.34, left; orange bold 17pt |
| UIT logo | top-right, right edge = 0.85 from slide edge, height 0.58 |
| Title box top | 0.52, max height 0.95 (≈2 lines at 28pt), width = content − logo − 0.35 |
| Accent rule | x = 0.85, y = title bottom + 0.14, full content width, thickness 3pt |
| Body area | top 1.86, bottom 6.60 (height 4.74) |
| Bottom bar | full width, height 0.42, `#333333`: course text left (white 12pt, shrink-to-fit ≥ 10), page number right (white) |
| Column gutter | 0.5 |

## Geometry — 4:3

Canvas 10 × 7.5 in, margin 0.62, content width 8.76, body 1.62 → 6.44.
Same rules, smaller type: title 26pt, body 19pt, table 14pt, page number 10pt.

## Type scale

| Role | 16:9 | 4:3 | Minimum (auto-shrink floor) |
| --- | --- | --- | --- |
| Slide title | 28 bold | 26 bold | 21 / 19 |
| Header tag (English) | 17 bold | 17 bold | — |
| Body bullet | 20 | 19 | 14 / 13 |
| Second-level bullet | 17 | 16 | 14 / 13 |
| Two-column heading | 17 bold | 16 bold | — |
| Table body | 17 | 14 | 11 / 10 |
| Caption / note | 12 | 11 | 10 |
| Bar text (course) | 12 white | 12 white | 10 |
| Page number | 11 white | 10 white | 10 (nothing smaller exists) |
| Cover school line 1 | 22 bold | 20 bold | 12 |
| Cover school line 2 | 16 | 15 | 11 |
| Cover title | 30 bold | 26 bold | fits down to 20 |
| Cover subtitle | 16 | 15 | 12 |
| Cover course | 16 bold | 14 bold | 11 |
| Cover meta | 13 | 12 | 10 |
| Section number | ≤ 84 bold | ≤ 84 bold | — |

Line spacing: 1.0 for titles, 1.05 for bullets, 1.15 for quotes.
Bullet indent 0.24 in (level 1), 0.58 in (level 2); bullet glyphs `•` and `–`.

## Cover

The cover is a photograph, not a typographic page: the campus photo
(`meta.background`, default `assets/background/uit.webp`) is crop-filled to the
full canvas, and one frosted panel sits on top.

1. photo — full-bleed, cover-mode crop (sides for wide photos, top/bottom for
   tall ones), never stretched; converted to PNG at build time
2. frosted panel — rounded rectangle (corner radius 5.5%), white at 78% alpha,
   width = min(80% of canvas, 11.0 in), centred vertically

Inside the panel, centred, all **black** on the translucent white (no logo, no
blue, nothing else):

1. school line 1 — 22 bold (`meta.school.line1`, default
   `ĐẠI HỌC CÔNG NGHỆ THÔNG TIN`)
2. school line 2 — 16 regular (default
   `TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN – ĐHQG TP.HCM`)
3. report title — 30 bold (26 on 4:3), largest size that fits the canvas
4. subtitle — 16 regular, optional
5. course — 16 bold (`meta.course`, mã môn – tên môn)
6. meta lines — 13 (địa danh, năm), optional

Every line is user data from the spec and absent fields are simply not drawn.
The whole stack is measured and re-fitted (size factor 1.0 → 0.58) so a long
Vietnamese title can never overflow the canvas.

The cover shows no group, no authors, no GVHD and no faculty — minimal by
request; contributor details belong in the speaker notes.

No page number, no header tag, no bottom bar on the cover.

## Page numbers

Real `slidenum` field (`<a:fld type="slidenum">`), so PowerPoint renumbers if slides
move. Format `n` (default) or `n/total`. `meta.page_numbers: "none"` disables them;
the auditor then does not require them either. The field sits inside the dark
bottom bar, right-aligned, **white** — it is part of the chrome, not a muted grey
footer element.

## Tables

Header row: `#EEF4FB` fill, bold `#236BB6` text, centred.
Body rows: white fill, black text.
Grid: 0.75pt `#D0D7DE` on all sides, cell padding 0.10 × 0.06.
Column widths: natural width from content, then stretched proportionally to fill the
full content column (never a shrink-wrapped table), unless `col_widths` is given.

## What "looks right" means

- Title left edge, rule, body left edge: one vertical line. Every slide.
- The orange English tag and the UIT logo sit on the same horizontal band above
  the title; the dark bar closes every content slide.
- The cover and the thanks slide are the only centred layouts.
- Section dividers are the only slides with a number larger than the title.
- No slide is filled more than ~70% of the body area; if it is, split it.
- Empty space is a design element here — a white slide with three strong bullets
  reads better on a projector than a dense one.