"""Page-by-page PDF text extractor using PyMuPDF with math span preservation."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
from typing import List
import pymupdf as fitz  # PyMuPDF

SUPERSCRIPT_MAP = {
    "0": "⁰",
    "1": "¹",
    "2": "²",
    "3": "³",
    "4": "⁴",
    "5": "⁵",
    "6": "⁶",
    "7": "⁷",
    "8": "⁸",
    "9": "⁹",
    "+": "⁺",
    "-": "⁻",
    "=": "⁼",
    "(": "⁽",
    ")": "⁾",
    "n": "ⁿ",
}

SUBSCRIPT_MAP = {
    "0": "₀",
    "1": "₁",
    "2": "₂",
    "3": "₃",
    "4": "₄",
    "5": "₅",
    "6": "₆",
    "7": "₇",
    "8": "₈",
    "9": "₉",
    "n": "ₙ",
    "k": "ₖ",
}


@dataclass
class ExtractedPage:
    pdf_page: int
    printed_page: int
    raw_text: str
    lines: List[str]


def compute_file_hash(pdf_path: Path) -> str:
    h = hashlib.sha256()
    with pdf_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _format_span_text(text: str, rel_role: str) -> str:
    stripped = text.strip()
    if not stripped:
        return text
    if rel_role == "sup":
        if all(c in SUPERSCRIPT_MAP for c in stripped):
            return "".join(SUPERSCRIPT_MAP[c] for c in stripped)
        return f"^{stripped}"
    if rel_role == "sub":
        if all(c in SUBSCRIPT_MAP for c in stripped):
            return "".join(SUBSCRIPT_MAP[c] for c in stripped)
        return f"_{stripped}"
    return text


def _extract_line_with_math(line: dict) -> str:
    spans = line.get("spans", [])
    if not spans:
        return ""

    # Determine dominant baseline and font size for the line
    sizes = [s.get("size", 10.0) for s in spans if s.get("text", "").strip()]
    if not sizes:
        return ""
    base_size = max(sizes)
    normal_y = [
        s["origin"][1]
        for s in spans
        if s.get("text", "").strip() and s.get("size", 10.0) >= base_size * 0.85 and "origin" in s
    ]
    base_y = sum(normal_y) / len(normal_y) if normal_y else (spans[0].get("origin", (0, 0))[1])

    parts: List[str] = []
    for s in spans:
        txt = s.get("text", "")
        if not txt:
            continue
        size = s.get("size", base_size)
        y = s.get("origin", (0, base_y))[1]
        role = "normal"
        if txt.strip() and size < base_size * 0.78:
            if y < base_y - base_size * 0.18:
                role = "sup"
            elif y > base_y + base_size * 0.12:
                role = "sub"
        parts.append(_format_span_text(txt, role))

    return "".join(parts)


def _detect_printed_page(lines: List[str], pdf_page_idx: int, page_height: float, raw_blocks: list) -> int:
    """Detect NCERT printed page number from header/footer corner blocks."""
    candidates = []
    for block in raw_blocks:
        if block.get("type", 0) != 0:
            continue
        bbox = block.get("bbox", (0, 0, 0, 0))
        y0, y1 = bbox[1], bbox[3]
        if y0 < page_height * 0.14 or y1 > page_height * 0.86:
            for line in block.get("lines", []):
                txt = "".join(sp.get("text", "") for sp in line.get("spans", [])).strip()
                if txt.isdigit() and 1 <= int(txt) <= 400:
                    candidates.append(int(txt))
    if candidates:
        return candidates[0]
    return pdf_page_idx


def extract_pdf_pages(pdf_path: Path) -> List[ExtractedPage]:
    doc = fitz.open(str(pdf_path))
    extracted: List[ExtractedPage] = []
    try:
        for idx, page in enumerate(doc, start=1):
            page_dict = page.get_text("dict")
            blocks = page_dict.get("blocks", [])
            page_height = page.rect.height
            lines: List[str] = []
            for block in blocks:
                if block.get("type", 0) != 0:
                    continue
                for line in block.get("lines", []):
                    line_txt = _extract_line_with_math(line).strip()
                    if line_txt:
                        lines.append(line_txt)
            printed_page = _detect_printed_page(lines, idx, page_height, blocks)
            extracted.append(
                ExtractedPage(
                    pdf_page=idx,
                    printed_page=printed_page,
                    raw_text="\n".join(lines),
                    lines=lines,
                )
            )
    finally:
        doc.close()
    return extracted
