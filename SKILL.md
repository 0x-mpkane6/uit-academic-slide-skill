---
name: uit-academic-slides
description: Build a UIT academic report deck (.pptx) from a PDF or Word báo cáo đồ án — cover is the UIT campus photo behind a frosted panel, content slides are white with Arial, bold #236BB6 titles, a short English section tag, the UIT logo top-right and a dark bar with the course at the bottom. All identity fields (school name, course, report title) come from the user or the deck spec, never from the skill. Use when the user asks to make/convert report slides ("làm slide báo cáo đồ án", "chuyển báo cáo sang slide", "slide seminar/bảo vệ đồ án", "slide theo mẫu UIT") or wants an existing deck restyled to this UIT baseline.
---

# UIT academic slides

Turn a report document into a defensible presentation in the UIT academic baseline:
white content slides, Arial, one blue accent, one logo top-right, page numbers in a
dark bar at the bottom. The cover is the UIT campus photo full-bleed behind one
frosted panel. The style is fixed and non-negotiable; the content is yours to
write from the report.

Everything is driven by a JSON **deck spec** rendered by `scripts/build_deck.py`.
Never hand-draw slides in python-pptx code: the spec keeps the deck reproducible
and machine-checkable.

## Style contract (do not deviate)

| Element | Value |
| --- | --- |
| Background | `#FFFFFF` on content slides; the cover is the UIT campus photo (`assets/background/uit.webp`) full-bleed |
| Font | `Arial` for every run, including tables and page numbers |
| Slide title | Arial **bold**, `#236BB6`, 28pt (16:9) / 26pt (4:3), left, one line preferred |
| Header tag | short English name of the section, Arial **bold** `#D86A1C`, 17pt, above the title |
| Body text | Arial regular, **black** `#000000`, 22pt (16:9) / 20pt (4:3) |
| Secondary text | captions / notes `#595959`, 10–12pt |
| Accent | full-width `#236BB6` rule under the title (built in) |
| Logo | UIT logo top-right on every content slide, height 0.58in |
| Bottom bar | full-width `#333333` bar: course (mã môn – tên môn) in white 12pt left, white page number right |
| Cover | campus photo + frosted white panel (78%): school name, report title, course — all **black** text, no group/authors |
| Page numbers | every slide after the cover, bottom-right in the bar, live `slidenum` field |

The `scripts/uitslides/theme.py` module is the single source of truth for these
values; `scripts/audit_deck.py` fails the build if the deck drifts from them.

## Workflow

Work in this order. Do not skip step 5 — a deck that passes the auditor and looks
wrong in the preview is worse than a deck that fails loudly.

1. **Confirm inputs** (ask only for what is missing). Nothing about the student,
   the course or the school is built in — every field below is user data:
   - source file: `.pdf` or `.docx` of the report
   - aspect ratio: `16:9` (default) or `4:3`
   - course (`mã môn – tên môn`, e.g. `NT204 – Hệ thống tìm kiếm, phát hiện và ngăn ngừa xâm nhập`)
   - report title (tên đồ án), exactly as on the report cover
   - school name lines — optional, default to UIT; override for another school
   - number of slides / outline — **the user decides the length**; see
     `references/content-rules.md` for a sensible budget per talk length

   The cover is deliberately minimal (school, title, course — no authors, no
   GVHD, no group). Put contributor details in the speaker notes or say them out
   loud instead.

2. **Extract the source**
   ```bash
   python scripts/extract_source.py <report.pdf> -o build/<name>_source --skip-pages 1-5
   ```
   Output: `build/<name>_source/source.md` (headings + paragraphs + inline
   `![fig-NNN](figures/...)`), `figures/`, `manifest.json` (headings, figures,
   page anchors). `--skip-pages` drops cover / lời cảm ơn / mục lục / danh sách hình.

3. **Outline before writing.** Read `source.md` top to bottom and produce a slide
   plan (10–15 slides for 12–15 minutes). Use `references/content-rules.md` for the
   slide budget, what to cut, and how to phrase Vietnamese bullet text. Write the
   plan down (chat or `build/<name>_outline.md`) before touching JSON.

4. **Write the deck spec** (`build/<name>.json`) using `references/slide-patterns.md`
   for every slide type. Reference figures with paths from the manifest, e.g.
   `"image": "build/report_source/figures/fig-002-p22-img.png"`.

5. **Build → audit → look**
   ```bash
   python scripts/build_deck.py build/<name>.json -o build/<name>.pptx --strict
   python scripts/audit_deck.py  build/<name>.pptx --strict
   python scripts/render_preview.py build/<name>.pptx          # PNG per slide
   ```
   Then **open the PNGs and read them**: `Read build/preview/Slide1.PNG` etc.
   Check on every slide: title fits one line, no bullet block touching the dark
   bar, figures not stretched, logo top-right, page number present in the bar,
   nothing orphaned on an otherwise empty slide. Fix the spec, rebuild, re-audit.
   Two clean passes before delivery.

6. **Deliver**: the `.pptx`, the rendered `.pdf` (`render_preview.py --pdf`), the
   spec JSON, and a 3-line note on what is placeholder (figures, numbers, names).

## Hard rules for content

- **One idea per slide.** If the title needs a comma, it is two slides.
- **≤ 6 bullets/slide, ≤ 14 words/bullet.** Body text 22pt means ~44 characters per
  line on 16:9; anything longer wraps into a paragraph and looks like a document.
- **Titles are claims, not labels.** "Random Forest đạt F1 0,982 với độ trễ 3,1 ms"
  beats "Kết quả". Keep the claim ≤ 8 words.
- **Numbers must come from the report.** Never invent a metric, dataset name, or
  baseline. If the report has no number, write prose or cut the slide.
- **Figures**: prefer the report's own figures; if a figure is a screenshot of a
  wall of text, drop it or rebuild it as bullets. Always carry the caption
  ("Hình 2.3: ...") so the hội đồng can trace it back.
- **Every deck ends with** a "Hạn chế" slide and a "thanks / Q&A" slide. Reported
  limitations are graded; hiding them is not.
- **Vietnamese typography**: keep diacritics, use a full space after punctuation,
  no ALL-CAPS body text, no "..." inside bullets.

## Commands

| Task | Command |
| --- | --- |
| starter spec | `python scripts/build_deck.py --init my_deck.json` |
| preview the plan | `python scripts/build_deck.py my_deck.json --outline` |
| build | `python scripts/build_deck.py my_deck.json -o build/my_deck.pptx` |
| build, fail on any warning | `... --strict` |
| style/a11y audit | `python scripts/audit_deck.py build/my_deck.pptx --strict` |
| PNG previews | `python scripts/render_preview.py build/my_deck.pptx` |
| PDF export | `python scripts/render_preview.py build/my_deck.pptx --pdf` |
| regenerate logos | `python scripts/prepare_logos.py` |

Requires Python 3.10+, `python-pptx`, `python-docx`, `pymupdf`, `pillow`,
optionally `pywin32` (PowerPoint rendering on Windows).

## Failure modes and fixes

| Symptom (from audit or preview) | Fix |
| --- | --- |
| `overflow` on a bullets slide | cut a bullet or shorten to ≤ 14 words; the builder already shrank to 16pt minimum |
| `title-color` / `title-bold` | a slide drew its own title box; use a `title` field on the slide instead |
| `font` finding | text came from a pasted shape or a table cell; rebuild the slide from the spec |
| table taller than the body | drop columns, or split into two slides |
| figure looks tiny | the source figure is portrait inside a landscape box; give it `image_full` |
| page number missing | slide was built with a custom type; only the built-in types emit the field |
| 4:3 deck looks cramped | same content, narrower column: cut bullets, don't shrink type below 16pt |

## Boundaries

- The cover is the campus photo + one frosted panel: school name, report title,
  course and the date line, all black text. No subtitle, no group, no authors,
  no GVHD, no faculty line — minimal by design; those details live in the notes.
- No standalone section-divider slides: each part of the talk starts as a normal
  content slide whose title is the section topic and whose content sits right
  below it.
- Every content slide carries the chrome from `content.pptx`: orange English tag
  top-left (`header` field, falls back to the slide title), UIT logo top-right,
  full-width blue rule, dark bar at the bottom with `meta.course` (mã môn – tên
  môn) and the white page number.
- This is an independent baseline, not a clone of any lab/corporate template. Do not
  copy a third-party template's master, backgrounds, or graphic assets into the repo.
  The cover carries UIT's official two-line lockup (`ĐẠI HỌC QUỐC GIA TP.HCM` /
  `TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN`) and nothing else — no lab, faculty or
  department branding, both lines overridable from `meta.school`.
- The logo draws one emblem from UIT's own public report template
  (`scripts/prepare_logos.py` documents the provenance). Swap it with
  `meta.logos.uit` if another school or faculty requires a different mark.
- The cover photo defaults to the bundled UIT campus (`assets/background/uit.webp`,
  converted to PNG at build time); override with `meta.background` for another deck.
- The builder never invents slide content and never edits the source report. School
  name, course and title all come from the spec — if the user has not given a
  field, ask instead of filling it in.

## Layout of this repo

```
SKILL.md                  this file
assets/logos/             uit-logo.png (+ prepare_logos.py provenance)
assets/background/        uit.webp — cover photo, crop-filled full-bleed
examples/example_deck.json  9-slide reference deck, copy the shapes from here
examples/example.pptx       that deck, pre-built — open it to see the target
references/               style-spec, slide-patterns, deck-schema, content-rules
scripts/                  build_deck, extract_source, audit_deck, render_preview
scripts/uitslides/        theme, measure, ooxml, spec, builder, extract, audit
tests/                    unit tests for the style contract and the pipeline
```