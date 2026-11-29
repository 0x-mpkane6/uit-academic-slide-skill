# Deck schema

The spec is one JSON file. `scripts/uitslides/spec.py` loads it, `builder.py`
renders it. Same spec → same deck, byte for byte, so a deck is always
reproducible and reviewable in a diff.

```json
{
  "meta": { ... },
  "slides": [ { "type": "...", ... }, ... ]
}
```

Unknown keys inside a slide are ignored (they are not an error). `meta` is
optional; omitted keys fall back to the defaults below.

---

## `meta`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `aspect` | string | `"16:9"` | `"16:9"` / `"wide"` / `"widescreen"` → 13.333×7.5 in. `"4:3"` / `"standard"` / `"classic"` → 10×7.5 in. Anything else is a hard error. |
| `scale` | number | `1.0` | Multiplies the type scale only (title, body, sub, table, page number, footer); geometry and margins stay fixed. `0.92` when a section runs dense, `1.08` for a large room. Floors still apply, so it can never push text below the minimum. |
| `page_numbers` | string | `"n"` | `"n"` → `2`, `3`, … · `"n/total"` → `2/14` · `"none"` → no numbers, and the auditor stops requiring them. |
| `course` | string | `""` | White text on the dark bottom bar of every content slide (mã môn – tên môn), e.g. `NT204 – Hệ thống tìm kiếm, phát hiện và ngăn ngừa xâm nhập`. Also the cover's course line. |
| `background` | path | `assets/background/uit.webp` | Cover photo, crop-filled full-bleed behind the frosted panel. |
| `logos.uit` | path | `assets/logos/uit-logo.png` | The single logo drawn top-right on every content slide. |
| `school.line1` | string | `ĐẠI HỌC CÔNG NGHỆ THÔNG TIN` | Bold school line on the cover. Override for another school. |
| `school.line2` | string | `TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN – ĐHQG TP.HCM` | Regular line under line1. |

Cover identity fields can be declared once in `meta` and reused, or set per
slide; the slide value wins. Nothing about the student, course or school is
hard-coded — if a field is missing, it is simply not drawn. The cover shows no
group, authors, GVHD or faculty by design.

Path rules: every `image` / `logos.*` / `background` value is resolved against
the spec file's own directory first, then the current working directory.
Absolute paths work. A relative path is what you want for a portable repo
(`"figures/fig-002.png"` next to the spec). The cover photo accepts `.webp`
(converted to PNG at build time) and the usual raster formats.

Type is **never** configurable — Arial is hard-coded in `theme.py` and verified
by the auditor. Same for the title colour `#236BB6`.

---

## `slides[]`

Common to every type:

| Key | Type | Meaning |
| --- | --- | --- |
| `type` | string | Required. One of the 11 types below. |
| `header` | string | Short **English** section tag above the title (orange bold), e.g. `"Proposed Architecture"`. Falls back to the slide `title` when absent. Not drawn on the cover. |
| `notes` | string | Speaker notes (Vietnamese is fine), written to the PowerPoint notes pane. |

Required fields per type (validated before anything is drawn):

| Type | Required |
| --- | --- |
| `title` | `title` |
| `section` | `title` |
| `agenda` | `title`, `items` |
| `bullets` | `title` |
| `two_column` | `title` |
| `figure` | `image` |
| `image_full` | `image` |
| `table` | `columns`, `rows` |
| `stats` | `items` |
| `quote` | `text` |
| `thanks` | — |

### `title` (cover)

Minimal by design: the campus photo full-bleed, one frosted panel, black text.
No logo, no group, no authors, no GVHD — contributor details belong in `notes`.
No page number, no header, no bottom bar.

| Key | Meaning |
| --- | --- |
| `title` | Tên đồ án / đề tài. Black bold, 30pt (26 on 4:3), re-fitted down to fit. |
| `subtitle` | One line under the title (optional). |
| `course` | Rendered as-is under the subtitle (mã môn – tên môn); falls back to `meta.course`. |
| `meta` | Array of trailing lines, e.g. `TP. Hồ Chí Minh, năm 2026`. |

```json
{
  "type": "title",
  "title": "Tái hiện và mở rộng phương pháp phát hiện tấn công mạng trong môi trường IoT bằng học máy và mô hình ngôn ngữ lớn",
  "subtitle": "Think Fast: phát hiện bất thường và suy luận ngôn ngữ trên thiết bị biên",
  "meta": ["TP. Hồ Chí Minh, năm 2026"],
  "notes": "Nhóm 5 – Lớp NT204.R11: Hùng, Long, Khang. GVHD: ThS. Đỗ Hoàng Hiển."
}
```

### `section`

`number` (string, `"01"`), `title`, `subtitle`. Big blue number, blue bold
title. Keep 3–5 per deck.

### `agenda`

`title`, `items[]` where each item is `{"title", "desc"}` (`desc` optional).
Auto two-column layout from 4 items up.

### `bullets`

`title`, `lead` (framing paragraph), `bullets[]`, `note` (grey footnote).
A bullet is either a plain string or `{"text": "...", "lead": "...", "level": 0|1}`;
`lead` is rendered bold before the text and is measured as bold, so it cannot
overflow silently.

### `two_column`

`title`, `left`, `right`. Each side is `{"heading", "bullets": [...]}` or
`{"heading", "text": "..."}`. The side heading is blue bold; bullets are black.

### `figure`

`image`, optional `title`, `caption`, `side_bullets[]`. Image takes 62% of the
content width, bullets fill the rest; without `side_bullets` the image is
centred full-width. Aspect ratio is always preserved.

### `image_full`

Same renderer as `figure` with `side_bullets` forced empty. For confusion
matrices, architecture diagrams, screenshots.

### `table`

`title`, `columns[]`, `rows[][]`, `align` (`"center"` centres body cells),
`col_widths` (relative weights, optional), `note`. Row length must equal
`len(columns)` or the build fails. Without `col_widths`, columns are sized to
their natural content width and then stretched to fill the content column.

### `stats`

`title`, `lead`, `items[]` = `{"value", "label", "desc"}`. 2–4 cards; values
render blue bold. `desc` optional.

### `quote`

`text`, `author`, `source`. One per deck. Blue bar, italic black text.

### `thanks`

`title`, `subtitle`, `contact[]`. Always last; still carries a page number.

---

## CLI behaviour

```
python scripts/build_deck.py deck.json -o build/deck.pptx [--strict] [--json]
python scripts/build_deck.py --init deck.json      # write a starter spec
python scripts/build_deck.py deck.json --outline   # print the plan, build nothing
```

- Validation problems (unknown type, missing field, missing image, table row
  mismatch, no bullets, bad aspect) are printed as `WARN` lines; `--strict`
  turns any of them into a non-zero exit.
- The build prints a per-slide line, so a silent omission is visible.

## Validation errors you will actually hit

| Message | Cause |
| --- | --- |
| `missing required field 'title'` | a content slide with no title |
| `image not found: build/.../fig-002.png` | figure path relative to the wrong directory — use the manifest's path verbatim |
| `row 2 has 3 cells, expected 4` | table row shorter than the header |
| `no bullets to render` | `bullets: []` — delete the slide instead |
| `unknown type 'text'` | that type does not exist; use `bullets` |