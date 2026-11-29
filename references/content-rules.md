# Content rules

The style is fixed by code. The content is the part that decides whether the
deck survives the hội đồng. These rules exist because every one of them was a
real failure in a real đồ án defence.

## 1. Slide budget

| Talk length | Content slides | Total with cover/agenda/thanks |
| --- | --- | --- |
| 8–10 min | 8–10 | 12–13 |
| 12–15 min (typical đồ án) | 11–13 | 15–17 |
| 20 min (KLTN) | 15–18 | 19–22 |

Budget ~50 s per content slide; a results table or a figure slide takes 70–90 s
because of questions. If the report is 60 pages and the talk is 12 minutes, you
are deliberately throwing away 90% of it — that is the job, not a compromise.

A slide budget of 30 means the report was copied, not summarised.

## 2. What to cut, in order

Cut from the top of this list until the deck fits the budget:

1. **Background theory** — the hội đồng already knows what a CNN is. Keep at most
   one slide that is specific to *your* problem (e.g. why sliding-window
   telemetry beats per-flow features).
2. **Dataset description** — one table row inside the experiment slide, not a
   slide of its own.
3. **Related work** — compress to one slide: 3 baselines, 3 numbers, one sentence
   on the gap you fill.
4. **Implementation detail** — library versions, file layout, class diagrams.
5. **Team process** — meeting logs, Gantt charts, "phân công công việc".
6. **Screenshots of terminals** — replace with one line of output in the text.

Never cut: the problem statement, your proposed contribution, the number that
proves it works, the limitations, and the demo.

## 3. One idea per slide

If the title needs a comma, it is two slides. A slide with two ideas is a slide
where the audience keeps neither.

- Bad: `Kết quả và hạn chế của mô hình` → split into a `table` slide and a
  `two_column` (hạn chế / hướng phát triển) slide.
- Bad: `Kiến trúc và pipeline xử lý` → `figure` (kiến trúc) then `bullets`
  (pipeline), or drop one.

## 4. Titles are claims

A title is the sentence you want the hội đồng to write down.

| Weak | Strong |
| --- | --- |
| `Kết quả` | `Random Forest đạt F1 0,982 với độ trễ 3,1 ms` |
| `Kiến trúc hệ thống` | `LLM chỉ nhận nhãn và ngữ cảnh, không thấy payload thô` |
| `Đánh giá` | `Gateway ESP32-S32 xử lý 1,4 sự kiện/giây` |
| `Hạn chế` | `Chưa kiểm chứng trên lưu lượng thật ngoài phòng lab` |

Rules: ≤ 8 words, no trailing colon, no "và", no "các vấn đề về". If you cannot
make it a claim, you do not know what the slide is for — delete it.

## 5. Bullets

- ≤ 6 bullets, ≤ 14 words each. 22pt Arial on 16:9 fits ~44 characters per line;
  beyond that a bullet becomes a paragraph and the slide reads like a document.
- **Front-load the keyword.** `Độ trễ: 0,9 s từ telemetry đến giải thích` beats
  `Kết quả đo đạc cho thấy độ trễ trung bình của toàn bộ pipeline là 0,9 s`.
- Use `lead` for the label so it renders bold: `{"lead": "Độ trễ:", "text": "0,9 s
  đầu-cuối trên testbed"}`.
- One level of nesting maximum, and only for sub-facts of the bullet above.
- No full sentences ending in `.` unless the bullet is genuinely prose.
- No `...`, no `&`, no ALL-CAPS inside body text.

### Phrasing in Vietnamese

- Keep diacritics everywhere, including inside tables and captions. A deck
  without diacritics reads as unedited.
- Decimal comma: `0,982` — matching the report. Keep the units in the header
  (`F1-score`, `Độ trễ (ms)`) instead of repeating them per cell.
- Prefer verbs over nominalisations: `giảm độ trễ` not `việc giảm độ trễ`.
- Keep English technical terms that the hội đồng uses (`edge gateway`,
  `baseline`, `F1-score`); do not translate `quantization` to `lượng tử hoá`
  unless the report already does.
- Full space after every punctuation mark, no space before `:` `,` `.`.

## 6. Numbers

Every number on a slide must be traceable to the report: the same value, the same
dataset, the same protocol. If you cannot find it in the report, do not type it.

- Never invent a baseline ("so với các nghiên cứu khác đạt 99%") — that sentence
  is what the hội đồng attacks first.
- Round consistently: `0,982` everywhere, not `98,2%` on one slide and `0.982` on
  the next.
- Always state the test set and the split in the slide or its `note`
  (`Trung bình 3 lần chạy, cùng tập test 20%`).
- A single strong number beats four mediocre ones: that is what `stats` is for.

## 7. Figures

- Prefer the report's own figures; they are already consistent with the text.
- One figure per slide. If it needs a legend longer than two lines, rebuild it.
- A screenshot of a wall of text is not a figure: cut it or turn it into bullets.
- Always carry the caption (`Hình 3.1: ...`) so the hội đồng can trace it back to
  the page.
- Say something the figure does not say. "Biểu đồ cho thấy kết quả" wastes the
  slide; "RF bão hoà sau 200 cây, thêm cây chỉ tăng chi phí" earns the slide.

## 8. Structure that works

```
title                        — what, by whom, when
agenda                       — 4 items, no more
bullets                      — Đặt vấn đề: the pain, with one real number
bullets / quote              — why existing IDS is not enough
figure                       — architecture (Đề xuất)
bullets                      — the 3 decisions that matter
table                        — datasets + baselines + protocol (Thực nghiệm)
table / image_full           — the result
stats                        — the 2–3 numbers you want remembered
image_full                   — demo / live evidence
two_column                   — hạn chế / hướng phát triển (Kết luận)
thanks                       — Q&A
```

No standalone section-divider pages: the part name goes into the slide title
and the content follows right below it.

Lead with the problem, not with the agenda. If the talk is only 8 minutes, merge
the problem and the proposal slides, and drop the demo.

## 9. Speaker notes

`notes` on each slide is the script, in Vietnamese, 2–4 sentences. Write it for
the person who will actually speak, including the number they must not forget.
This is also the only place a full sentence belongs.

## 10. Before you call it done

- One title per slide sounds like a claim when read alone, in order.
- Every number appears in the report.
- The "Hạn chế" slide exists and is honest — hiding limitations is graded
  harder than having them.
- Nothing on a slide is a placeholder you forgot to replace.
- Read the rendered PNGs, not the JSON.