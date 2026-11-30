# uit-academic-slide-skill

Một **Agent Skill** (kèm toolchain Python nhỏ, chạy được độc lập) giúp agent biến
báo cáo đồ án — `.pdf` hoặc `.docx` — thành slide bảo vệ theo chuẩn UIT:

- **Bìa**: ảnh campus UIT tràn viền, phía trên là một panel mờ chứa tên trường,
  tên đồ án và tên môn — chữ đen, không có nhóm/tác giả/GVHD.
- **Slide nội dung**: nền trắng, toàn bộ chữ **Arial**, tiêu đề in đậm `#236BB6`,
  gạch chân xanh full-width, tag tiếng Anh màu cam, logo UIT góc phải trên.
- **Cuối slide**: thanh xám đậm chứa `mã môn – tên môn` và số trang (field động).
- 16:9 mặc định, đổi sang 4:3 chỉ bằng một key trong spec.

Cách hoạt động: báo cáo → `extract_source` → `source.md` + `figures/` → agent viết
một file JSON **deck spec** → `build_deck` → `.pptx` → `audit_deck` kiểm tra style →
`render_preview` xuất PNG để mở ra xem. Slide là hàm của một file JSON, không phải
code python-pptx viết tay, nên sửa nội dung là một diff chứ không phải mò.

## Xem slide mẫu

`examples/` có sẵn một deck build hoàn chỉnh — **không cần cài gì**, mở là xem:

| File | Là gì |
| --- | --- |
| [`examples/example.pptx`](examples/example.pptx) | 9 slide mẫu (bìa + 8 slide nội dung), mở bằng PowerPoint / Keynote / Google Slides |
| [`examples/example_deck.json`](examples/example_deck.json) | spec sinh ra deck đó — copy file này, sửa `meta` và `slides` là ra deck của bạn |
| `examples/figures/` | hình mà spec tham chiếu, dùng làm mẫu đường dẫn |

`example.pptx` là **output**, đừng sửa tay: sửa JSON rồi build lại.

```bash
python scripts/build_deck.py examples/example_deck.json -o examples/example.pptx --strict
```

Nếu sửa `theme.py` hoặc `builder.py`, chạy lại lệnh trên để file mẫu khớp với code
hiện tại (file mẫu được commit nên rất dễ lệch).

## Cấu trúc repo

```
SKILL.md                 Hợp đồng của agent: workflow 6 bước, style contract,
                         quy tắc nội dung, các lỗi thường gặp. Đây là file agent đọc.
references/              Tài liệu tra cứu: style-spec (giá trị style), slide-patterns
                         (mẫu từng loại slide), deck-schema (schema JSON),
                         content-rules (số slide, cách viết bullet tiếng Việt).
assets/logos/            uit-logo.png — logo duy nhất, vẽ góc phải trên mọi slide.
assets/background/       uit.webp — ảnh bìa, crop-fill tràn viền.
scripts/                 CLI mỏng: build_deck, extract_source, audit_deck,
                         render_preview, prepare_logos.
scripts/uitslides/       Phần lõi: theme (nguồn chân lý của style), measure (đo chữ
                         bằng metric Arial thật), spec (đọc/validate JSON),
                         builder (dựng pptx), extract (PDF/DOCX → markdown), audit.
examples/                example_deck.json (spec mẫu) + example.pptx (deck 9 slide đã
                         build, xem ngay không cần cài đặt) + figures/.
tests/                   95 test: đo chữ, schema, và test âm cho auditor.
build/                   Output: pptx, pdf, PNG preview, source đã trích. Không commit.
```

## Cài đặt

Yêu cầu **Python 3.10+** và font **Arial** đã cài (Windows/macOS có sẵn; Linux cài
`ttf-mscorefonts-installer`).

```bash
pip install -r requirements.txt     # python-pptx, python-docx, pymupdf, pillow, pywin32
```

`pywin32` chỉ cài trên Windows để `render_preview.py` render bằng PowerPoint; trên
máy khác script tự fallback sang LibreOffice. Kiểm tra cài đặt:

```bash
python -m unittest discover -s tests -t .      # phải pass hết 95 test
```

Kiểm tra file mẫu đã commit vẫn đúng style, và render PNG ra `build/` (không ghi vào
`examples/`):

```bash
python scripts/audit_deck.py  examples/example.pptx --strict
python scripts/render_preview.py examples/example.pptx -o build/example_preview
```

Quy trình đầy đủ khi làm một deck thật (xem `SKILL.md` để biết chi tiết từng bước):

```bash
python scripts/extract_source.py report.pdf -o build/report_source --skip-pages 1-5
python scripts/build_deck.py --init build/deck.json
python scripts/build_deck.py build/deck.json -o build/deck.pptx --strict
python scripts/audit_deck.py  build/deck.pptx --strict
python scripts/render_preview.py build/deck.pptx --pdf
```

## Lưu ý

- **`build/` nằm trong `.gitignore`** — pptx, pdf, PNG đều là output tái tạo được.
  Nhưng **file spec JSON nên đặt ngoài `build/`** (ví dụ `decks/<tên>.json`) nếu muốn
  commit: mất spec là mất khả năng dựng lại deck.
- **Skill không bịa nội dung.** Tên trường, tên môn, tên đồ án đều lấy từ spec; thiếu
  field nào thì phải hỏi user, không tự điền. Số liệu, tên dataset, baseline phải lấy
  từ báo cáo gốc.
- **Pass audit ≠ đúng về thị giác.** Luôn mở PNG preview ra đọc: tiêu đề tràn dòng,
  bullet chạm thanh đen, hình bị kéo méo chỉ mắt người thấy được.
- **Hình vector trong PDF không trích được** (PyMuPDF chỉ lấy ảnh raster). Chart vẽ
  bằng vector thì export lại PNG ≥ 200 dpi rồi thêm vào spec bằng đường dẫn.
- **`.doc` cũ bị từ chối**, phải chuyển sang `.docx` trước. Extraction chỉ là text:
  nó không tự chọn số liệu hay viết kết luận thay bạn.
- **Muốn đổi style thì sửa `scripts/uitslides/theme.py`** — đó là nguồn chân lý duy
  nhất, `audit.py` import cùng token nên auditor tự đi theo, không cãi nhau với style.
- **Không copy template bên thứ ba.** Layout là baseline viết từ đầu; logo lấy từ
  template báo cáo công khai của UIT qua `scripts/prepare_logos.py` (script ghi rõ
  nguồn). Không có branding của lab/khoa nào được đóng gói kèm.