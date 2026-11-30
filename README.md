# uit-academic-slide-skill

`uit-academic-slide-skill` là một **AI Agent Skill** tạo slide thuyết trình từ file
báo cáo đồ án (`.pdf` hoặc `.docx`), giúp sinh viên UIT giảm thời gian làm slide sau khi đã có file báo cáo.

Skill sử dụng template học thuật, sử dụng nền trắng, toàn bộ nội dung sử dụng font **Arial**, tiêu đề xanh đậm, có logo trường và được đánh số trang. Slide mặc định sử dụng size **16:9** và có thể đổi sang **4:3**.

> Đây là công cụ **hỗ trợ** giảm thời gian dựng slide từ đầu, **không** thay thế được việc
> tự làm slide. Chất lượng deck còn phụ thuộc vào mô hình AI bạn dùng, độ chi tiết của báo
> cáo nguồn và độ chi tiết của prompt - deck tạo ra vẫn cần đọc lại và chỉnh sửa trước khi
> bảo vệ.

Có thể xem slide mẫu tại: [`examples/example.pptx`](examples/example.pptx)

<p align="center">
  <img src="docs/cover.jpg" alt="Bìa slide: ĐẠI HỌC QUỐC GIA TP.HCM / TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN" width="100%">
</p>

*Bìa: **ĐẠI HỌC QUỐC GIA TP.HCM** / **TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN**, ảnh campus sau panel mờ.*

<p align="center">
  <img src="docs/content.jpg" alt="Slide nội dung: dàn ý 5 phần, tag Outline, logo góc phải, thanh tên môn và số trang" width="100%">
</p>

*Slide nội dung: tag tiếng Anh màu cam, gạch chân xanh, logo góc phải, thanh tên môn và số trang.*

## Cấu trúc repo

```
uit-academic-slide-skill/
├── SKILL.md              # workflow 6 bước, style, quy tắc nội dung
├── references/           # tra cứu: style-spec, slide-patterns, deck-schema, content-rules
├── assets/
│   ├── logos/            # uit-logo.png — logo uit
│   └── background/       # uit.webp — ảnh bìa cho trang cover
├── scripts/              # CLI: build_deck, extract_source, audit_deck, render_preview
│   └── uitslides/        # lõi: theme, measure, spec, builder, extract, audit
├── examples/             # example_deck.json + example.pptx (deck mẫu đã build) + figures/
├── docs/                 # 2 ảnh chụp showcase
├── tests/                # 95 test: đo chữ, schema, test âm cho auditor
└── build/                # output: pptx, pdf, PNG preview, source - tự tạo khi sử dụng skill
```

## Cài đặt Skill
Đặt toàn bộ thư mục `uit-academic-slide-skill` vào thư mục `skills/` của agent đang dùng: 
- **Linux/macOS:** `~/.qoder/skills/uit-academic-slide-skill/`
- **Windows:** `C:\Users\<tên>\.qoder\skills\uit-academic-slide-skill\`

*Agent khác (Cursor, Codex, ...): mở thư mục cấu hình của agent đó và làm tương tự như Qoder.*

## Cách sử dụng

1. Trên thanh chatbox chọn skill `/uit-academic-slide-skill`.
2. Đính kèm báo cáo gốc (`.pdf` hoặc `.docx`).
3. Nhập prompt mô tả deck bạn muốn. Nêu rõ:
   - **mã môn – tên môn** 
   - **tên đề tài** 
   - **số slide + thời lượng** 
   - **outline** 

Thiếu field nào agent sẽ hỏi lại, không tự điền.

**Ví dụ**: 
```text
/uit-academic-slide-skill Làm slide báo cáo đồ án cuối kì dựa trên file báo cáo tôi đã viết "bao_cao_example.pdf". 

Cụ thể:
- Tên đề tài: Tái hiện và mở rộng phương pháp phát hiện tấn công mạng trong môi trường IoT bằng học máy và mô hình ngôn ngữ lớn
- Môn: NT204 - Hệ thống tìm kiếm, phát hiện và ngăn ngừa xâm nhập
- Tỉ lệ 16:9

Cấu trúc slide:
- Gồm 5 mục: đặt vấn đề, kiến trúc đề xuất, thực nghiệm, kết quả và thảo luận, kết luận.
- Mỗi phần gồm 1-3 slide tùy nội dung, báo cáo được trình bày trong khảong 15 phút.

Các hình ảnh, kết quả tiêu biểu lấy từ file báo cáo được đính kèm.
```

**Skill tự đọc báo cáo.** Chỉ cần đính kèm file `.pdf` hoặc `.docx`, skill tự lấy nội
dung và hình ảnh từ báo cáo rồi đề xuất outline cho bạn duyệt - không cần tóm tắt lại
nội dung trong prompt.

**Prompt càng cụ thể càng tốt** ở những gì báo cáo không nói ra: số slide và thời lượng,
mạch trình bày, phần nào cần nhấn để ăn điểm hội đồng, phần nào muốn lược, có đưa hạn
chế lên slide hay không, giọng văn trang trọng hay kỹ thuật. Càng rõ càng ít phải sửa.

## Giấy phép

Code trong repo dùng giấy phép **MIT** — xem [`LICENSE`](LICENSE).

Riêng `assets/logos/`, `assets/background/` và ảnh chụp trong `docs/` có chứa logo và ảnh
campus của UIT, **không** thuộc phạm vi MIT; chỉ dùng cho slide báo cáo học tập tại UIT.
Dùng ở nơi khác thì thay bằng asset của bạn qua `meta.logos.uit` và `meta.background`.