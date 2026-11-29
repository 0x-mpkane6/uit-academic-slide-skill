# Slide patterns

Every slide is one JSON object in `slides[]`. Unknown keys are ignored, so it is
safe to leave `notes` (speaker notes) on any slide. Copy shapes from
`examples/example_deck.json`.

Common keys on any slide: `notes` (string → PowerPoint speaker notes),
`header` (short English section tag drawn in orange bold above the title;
falls back to the slide title when absent — not drawn on the cover).

---

## 1. `title` — cover

```json
{
  "type": "title",
  "title": "Tái hiện và mở rộng phương pháp phát hiện tấn công mạng trong môi trường IoT",
  "subtitle": "Think Fast: phát hiện bất thường và suy luận ngôn ngữ trên thiết bị biên",
  "meta": ["TP. Hồ Chí Minh, năm 2026"],
  "notes": "Nhóm 5 – Lớp NT204.R11: Hùng, Long, Khang. GVHD: ThS. Đỗ Hoàng Hiển."
}
```

- `title`: tên đồ án, ≤ 18 words. Long titles re-fit down to 20pt instead of overflowing.
- `subtitle`: one line, plain black. Optional.
- `course`: falls back to `meta.course` (mã môn – tên môn).
- `meta`: 1–4 trailing lines (địa danh + thời gian).
- School name, campus photo and the frosted panel are automatic; every run on
  the cover is black on the translucent white layer.
- Minimal by design: no group, no authors, no GVHD, no faculty line. Put those
  in `notes` and say them out loud.
- No page number, no header tag, no bottom bar on the cover.

---

## 2. `section` — divider

```json
{ "type": "section", "header": "Background", "number": "01", "title": "Đặt vấn đề",
  "subtitle": "Vì sao cần suy luận ngay tại gateway?" }
```

Big blue number (≤ 84pt) + blue bold title + optional black subtitle, all left
aligned over a short rule. Use 3–5 of these in a 12–15 minute talk, no more.

---

## 3. `agenda` — table of contents

```json
{ "type": "agenda", "header": "Outline", "title": "Nội dung báo cáo",
  "items": [
    { "title": "Đặt vấn đề", "desc": "Giới hạn của IDS truyền thống" },
    { "title": "Kiến trúc đề xuất", "desc": "Pipeline IDS + LLM tại gateway" },
    { "title": "Thực nghiệm", "desc": "IoTID20, 5 mô hình baseline" },
    { "title": "Kết quả", "desc": "Độ chính xác, độ trễ, chi phí" }
  ] }
```

Numbered `01`, `02`, … One column for ≤ 3 items, two columns from 4. `desc` is
optional; keep it ≤ 12 words.

---

## 4. `bullets` — the workhorse

```json
{ "type": "bullets", "header": "Background",
  "title": "Giới hạn của IDS truyền thống",
  "lead": "Mô hình phát hiện hiện nay trả về nhãn nhưng thiếu ngữ cảnh để ra quyết định.",
  "bullets": [
    { "lead": "Chỉ có nhãn:", "text": "“DDoS”, “Port Scan” không giải thích nguyên nhân." },
    { "lead": "Phụ thuộc cloud:", "text": "Đẩy toàn bộ luồng dữ liệu lên cloud làm tăng độ trễ." },
    { "text": "Thiết bị biên tài nguyên hạn chế, không chạy được mô hình lớn trực tiếp." }
  ],
  "note": "Yêu cầu: suy luận có ngữ cảnh, độ trễ thấp, chạy trên gateway." }
```

- `lead` (slide level): one-sentence framing paragraph in black, not bulleted.
- `bullets`: string or object; `lead` inside an object is rendered **bold** before
  the text (measured correctly, so it never overflows).
- `level: 1` for a second-level bullet (indented, 88% size, `–` glyph).
- `note`: grey italic footnote at the bottom of the body area (use for source, caveat).

Budget: ≤ 6 bullets, ≤ 14 words each. The builder auto-shrinks 20 → 14pt; if it still
overflows, the audit fails and the answer is "cut a bullet".

---

## 5. `two_column` — comparison / pros-cons

```json
{ "type": "two_column", "title": "Hạn chế và hướng phát triển",
  "left":  { "heading": "Hạn chế",
             "bullets": ["Chưa thử trên gateway thật ở quy mô lớn", "Phụ thuộc LLM cục bộ"] },
  "right": { "heading": "Hướng phát triển",
             "bullets": ["Lượng tử hoá mô hình cho ESP32-S3", "Đánh giá trên CIC-IoT 2023"] } }
```

Each side may instead use `"text": "..."` for one paragraph (no bullets).
≤ 4 bullets per side.

---

## 6. `figure` — image + commentary

```json
{ "type": "figure", "header": "Proposed Architecture", "title": "Kiến trúc tổng thể",
  "image": "build/report_source/figures/fig-002-p22-img.png",
  "caption": "Hình 2.2: Pipeline IDS–LLM trên testbed ESP32",
  "side_bullets": [
    { "lead": "Tầng thu thập:", "text": "gateway nhận telemetry theo cửa sổ trượt." },
    { "lead": "Tầng phát hiện:", "text": "Random Forest, CNN-LSTM trả nhãn và xác suất." }
  ] }
```

Image occupies 62% of the width; `side_bullets` fills the rest. Without
`side_bullets` the image is centred at full width. Aspect ratio is always preserved
(never stretched); the caption is grey 12pt, centred.

Rule of thumb: a figure slide needs ≤ 3 bullets, and the bullets must say something
the figure does not already say.

---

## 7. `image_full` — one big picture

```json
{ "type": "image_full", "title": "Ma trận nhầm lẫn của 6 mô hình",
  "image": "build/report_source/figures/fig-001-p16-img.png",
  "caption": "Hình 3.1: Ma trận nhầm lẫn trên tập test IoTID20" }
```

Use for: confusion matrices, architecture diagrams, screenshots of the running
system. Do not put prose next to a dense figure.

---

## 8. `table` — results

```json
{ "type": "table", "header": "Experimental Results", "title": "Kết quả trên tập kiểm thử IoTID20",
  "columns": ["Mô hình", "F1-score", "Độ trễ (ms)"],
  "rows": [["Random Forest", "0,982", "3,1"], ["CNN-LSTM", "0,977", "18,6"]],
  "align": "center",
  "col_widths": [2, 1, 1.4],
  "note": "Trung bình 3 lần chạy, cùng tập test 20%." }
```

- `align`: `center` centres body cells (header is always centred).
- `col_widths`: relative weights; omit to auto-size then stretch to full width.
- Vietnamese decimal comma in cells; bold the winning row is **not** supported —
  put the winner in the title instead ("Random Forest dẫn đầu với F1 0,982").

---

## 9. `stats` — 2–4 KPI cards

```json
{ "type": "stats", "header": "Experimental Results", "title": "Kết quả nổi bật",
  "lead": "Pipeline giữ độ trễ dưới một giây trong khi vẫn đạt F1 trên 98%.",
  "items": [
    { "value": "98,2%", "label": "F1-score", "desc": "Random Forest trên tập test" },
    { "value": "0,9 s", "label": "Độ trễ đầu-cuối", "desc": "Từ telemetry đến giải thích" },
    { "value": "12", "label": "Loại tấn công", "desc": "Được phân loại và giải thích" }
  ] }
```

Values are blue bold; the value must be a number the report actually produced.
Maximum 4 cards.

---

## 10. `quote` — one sentence that matters

```json
{ "type": "quote", "header": "Takeaway",
  "text": "Điểm khác biệt không nằm ở mô hình phát hiện, mà ở khả năng biến cảnh báo thành quyết định.",
  "author": "Nhóm 5", "source": "Báo cáo đồ án NT204" }
```

Use once, at a turn in the argument — not as decoration. Blue vertical bar, italic
black text, grey signature.

---

## 11. `thanks` — closing

```json
{ "type": "thanks", "header": "Q&A", "title": "Xin cảm ơn Quý Thầy Cô",
  "subtitle": "Nhóm sẵn sàng nhận câu hỏi và góp ý",
  "contact": ["Nhóm 5 – Lớp NT204.R11", "Email: nhom5@uit.edu.vn"] }
```

Always the last slide; it carries the dark bar and a page number like any other.

---

## Ordering template for a đồ án bảo vệ

```
title → agenda → section 01 → bullets ×2 (vấn đề) → section 02 →
figure (kiến trúc) → bullets (pipeline) → section 03 → table (kết quả) →
stats (điểm nhấn) → image_full (demo/screenshot) → section 04 →
two_column (hạn chế / hướng phát triển) → quote (optional) → thanks
```

That is 14–16 slides ≈ 13 minutes at ~50s per content slide.