"""Turn a report (PDF or DOCX) into markdown + figures the agent can outline from.

The goal is not perfect layout recovery — it is a faithful, ordered text stream
with headings marked, figures saved as files and page/label anchors preserved, so
the slide outline can cite where each claim came from.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

MIN_FIGURE_PX = 180  # ignore icons/decoration smaller than this on either side
MIN_FIGURE_BYTES = 6_000


@dataclass
class Figure:
    id: str
    path: Path
    page: int | None
    width: int
    height: int
    caption: str = ""


@dataclass
class ExtractResult:
    source: Path
    markdown: str
    figures: list[Figure] = field(default_factory=list)
    pages: int = 0
    headings: list[str] = field(default_factory=list)
    out_dir: Path | None = None

    def to_dict(self) -> dict:
        return {
            "source": str(self.source),
            "pages": self.pages,
            "headings": self.headings,
            "figures": [
                {
                    "id": f.id,
                    "path": str(f.path),
                    "page": f.page,
                    "width": f.width,
                    "height": f.height,
                    "caption": f.caption,
                }
                for f in self.figures
            ],
            "markdown": str(self.out_dir / "source.md") if self.out_dir else None,
        }


def _slug(text: str, fallback: str) -> str:
    ascii_text = (
        text.replace("đ", "d").replace("Đ", "D")
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    return slug[:48] or fallback


def _raw_line_text(line: dict) -> str:
    """Rebuild a PDF line char by char, inserting spaces the PDF encoded as gaps.

    Many Vietnamese PDFs (XeLaTeX) position words by kerning instead of emitting
    a space glyph, which turns "độ trễ" into "độtrễ". Character bboxes still show
    the gap, so measure it and put the space back.
    """
    parts: list[str] = []
    prev_x1: float | None = None
    for span in line.get("spans", []):
        size = span.get("size", 11.0)
        for char in span.get("chars", []):
            glyph = char.get("c", "")
            if not glyph:
                continue
            x0, x1 = char["bbox"][0], char["bbox"][2]
            if parts and prev_x1 is not None and glyph != " ":
                if x0 - prev_x1 > size * 0.12 and not parts[-1].endswith((" ", "-")):
                    parts.append(" ")
            parts.append(glyph)
            prev_x1 = x1
    return "".join(parts)


def _line_text(line: dict) -> str:
    """Join the spans of one PDF line, restoring spaces lost to kerning."""
    parts: list[str] = []
    prev_x1: float | None = None
    for span in line.get("spans", []):
        text = span.get("text", "")
        if not text:
            continue
        x0 = span["bbox"][0]
        if parts and prev_x1 is not None:
            gap = x0 - prev_x1
            if (
                gap > span.get("size", 11.0) * 0.18
                and not parts[-1].endswith((" ", "-"))
                and not text.startswith(" ")
            ):
                parts.append(" ")
        parts.append(text)
        prev_x1 = span["bbox"][2]
    return "".join(parts)


def _parse_pages(spec: str) -> set[int]:
    """Parse ``1-5,8`` into a page set (1-based)."""
    pages: set[int] = set()
    for chunk in str(spec or "").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            start, _, end = chunk.partition("-")
            try:
                pages.update(range(int(start), int(end) + 1))
            except ValueError:
                continue
        elif chunk.isdigit():
            pages.add(int(chunk))
    return pages


# --------------------------------------------------------------------------- pdf


def extract_pdf(path: Path, out_dir: Path, max_figures: int = 40,
                skip_pages: str = "") -> ExtractResult:
    import pymupdf

    skip = _parse_pages(skip_pages)

    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(exist_ok=True)

    doc = pymupdf.open(str(path))
    figures: list[Figure] = []
    seen_hashes: set[str] = set()
    lines_out: list[str] = []
    headings: list[str] = []

    for page_number, page in enumerate(doc, start=1):
        if page_number in skip:
            continue
        blocks = page.get_text("rawdict")["blocks"]
        # body size = most common span size on the page
        sizes: dict[float, int] = {}
        for block in blocks:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    chars = span.get("chars", [])
                    if chars:
                        size = round(span["size"], 1)
                        sizes[size] = sizes.get(size, 0) + len(chars)
        body_size = max(sizes, key=sizes.get) if sizes else 11.0

        text_blocks = []
        for block in blocks:
            if block.get("type") != 0:
                continue
            line_texts = [_raw_line_text(line) for line in block.get("lines", [])]
            text = re.sub(r"\s+", " ", " ".join(t for t in line_texts if t.strip())).strip()
            if not text:
                continue
            span_sizes = [
                span["size"] for line in block.get("lines", []) for span in line["spans"]
                if span.get("chars")
            ]
            bold = any(
                "bold" in span.get("font", "").lower()
                for line in block.get("lines", []) for span in line["spans"]
            )
            size = round(max(span_sizes), 1) if span_sizes else body_size
            text_blocks.append(
                {"text": text, "y": block["bbox"][1], "size": size, "bold": bold}
            )
        text_blocks.sort(key=lambda b: (round(b["y"] / 6), b["y"]))

        # figures on this page, keyed by their vertical position
        page_figures: list[tuple[float, Figure]] = []
        for image in page.get_images(full=True):
            if len(figures) >= max_figures:
                break
            xref = image[0]
            try:
                pix = pymupdf.Pixmap(doc, xref)
            except Exception:
                continue
            if pix.width < MIN_FIGURE_PX or pix.height < MIN_FIGURE_PX:
                continue
            if pix.n - pix.alpha >= 4:
                pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
            data = pix.tobytes("png")
            if len(data) < MIN_FIGURE_BYTES:
                continue
            digest = hashlib.md5(data).hexdigest()
            if digest in seen_hashes:
                continue
            seen_hashes.add(digest)
            figure_id = f"fig-{len(figures) + 1:03d}"
            name = f"{figure_id}-p{page_number}-{_slug('', 'img')}.png"
            target = fig_dir / name
            target.write_bytes(data)
            rects = page.get_image_rects(xref)
            y = min((r.y0 for r in rects), default=0.0)
            figure = Figure(figure_id, target, page_number, pix.width, pix.height)
            figures.append(figure)
            page_figures.append((y, figure))

        if page_number > 1:
            lines_out.append(f"\n<!-- page: {page_number} -->\n")

        for block in text_blocks:
            # flush figures that sit above this block
            while page_figures and page_figures[0][0] <= block["y"]:
                _, figure = page_figures.pop(0)
                lines_out.append(f"\n![{figure.id}](figures/{figure.path.name})\n")
            delta = block["size"] - body_size
            if delta >= 3.5:
                level = 1
            elif delta >= 1.5 or (block["bold"] and delta >= 0.4):
                level = 2
            elif delta >= 0.4:
                level = 3
            else:
                level = 0
            if level:
                lines_out.append(f"\n{'#' * level} {block['text']}\n")
                headings.append(block["text"])
            else:
                lines_out.append(f"{block['text']}\n")
        while page_figures:
            _, figure = page_figures.pop(0)
            lines_out.append(f"\n![{figure.id}](figures/{figure.path.name})\n")

    markdown = "\n".join(lines_out)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).strip() + "\n"
    (out_dir / "source.md").write_text(markdown, encoding="utf-8")

    result = ExtractResult(
        source=path,
        markdown=markdown,
        figures=figures,
        pages=doc.page_count,
        headings=headings,
        out_dir=out_dir,
    )
    doc.close()
    return result


# -------------------------------------------------------------------------- docx


def _docx_image_blips(paragraph) -> list[str]:
    from docx.oxml.ns import qn

    ids = []
    for blip in paragraph._p.iter(qn("a:blip")):
        for attr in ("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed",
                     "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}link"):
            value = blip.get(attr)
            if value:
                ids.append(value)
    return ids


def extract_docx(path: Path, out_dir: Path, max_figures: int = 40) -> ExtractResult:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(exist_ok=True)
    document = Document(str(path))

    figures: list[Figure] = []
    seen_hashes: set[str] = set()
    headings: list[str] = []
    out: list[str] = []

    def save_image(rel_id: str) -> Figure | None:
        if len(figures) >= max_figures:
            return None
        try:
            part = document.part.related_parts[rel_id]
        except KeyError:
            return None
        blob = part.blob
        if len(blob) < MIN_FIGURE_BYTES:
            return None
        digest = hashlib.md5(blob).hexdigest()
        if digest in seen_hashes:
            return None
        try:
            from PIL import Image

            with Image.open(io.BytesIO(blob)) as image:
                width, height = image.size
                if width < MIN_FIGURE_PX or height < MIN_FIGURE_PX:
                    return None
                figure_id = f"fig-{len(figures) + 1:03d}"
                target = fig_dir / f"{figure_id}{Path(part.partname).suffix or '.png'}"
                target.write_bytes(blob)
        except Exception:
            return None
        seen_hashes.add(digest)
        figure = Figure(figure_id, target, None, width, height)
        figures.append(figure)
        return figure

    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            paragraph = Paragraph(child, document)
            for rel_id in _docx_image_blips(paragraph):
                figure = save_image(rel_id)
                if figure:
                    out.append(f"\n![{figure.id}](figures/{figure.path.name})\n")
            text = paragraph.text.strip()
            if not text:
                continue
            style = (paragraph.style.name or "").lower()
            if style.startswith("heading"):
                level = int(re.sub(r"\D", "", style) or 2)
                out.append(f"\n{'#' * min(level, 6)} {text}\n")
                headings.append(text)
            elif "list" in style:
                out.append(f"- {text}")
            else:
                out.append(f"{text}\n")
        elif tag == "tbl":
            table = Table(child, document)
            rows = [[cell.text.strip().replace("\n", " ") for cell in row.cells]
                    for row in table.rows]
            if not rows:
                continue
            header = "| " + " | ".join(rows[0]) + " |"
            divider = "| " + " | ".join("---" for _ in rows[0]) + " |"
            body_rows = ["| " + " | ".join(row) + " |" for row in rows[1:]]
            out.append("\n" + "\n".join([header, divider, *body_rows]) + "\n")

    markdown = "\n".join(out)
    markdown = re.sub(r"\n{3,}", "\n\n", markdown).strip() + "\n"
    (out_dir / "source.md").write_text(markdown, encoding="utf-8")

    return ExtractResult(
        source=path,
        markdown=markdown,
        figures=figures,
        pages=0,
        headings=headings,
        out_dir=out_dir,
    )


def extract(path: str | Path, out_dir: str | Path | None = None,
            max_figures: int = 40, skip_pages: str = "") -> ExtractResult:
    source = Path(path).resolve()
    if not source.exists():
        raise FileNotFoundError(f"source not found: {source}")
    out = Path(out_dir) if out_dir else Path("build") / f"{source.stem}_source"
    out = out.resolve()
    suffix = source.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(source, out, max_figures, skip_pages)
    if suffix in {".docx", ".doc"}:
        if suffix == ".doc":
            raise ValueError("legacy .doc is not supported; save the report as .docx first")
        return extract_docx(source, out, max_figures)
    raise ValueError(f"unsupported source type: {suffix} (use .pdf or .docx)")