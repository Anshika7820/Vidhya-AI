"""Parse NCERT chapter sections and classify passage kinds."""

from dataclasses import dataclass
import re
from typing import List

from app.ingestion.pdf_extractor import ExtractedPage
from app.ingestion.text_cleaner import clean_page_lines

SECTION_HEADING_RE = re.compile(r"^(\d+\.\d+)\s+((?:[A-Z]|nth\b)[A-Za-z0-9 ,\-()]+)$")
EXERCISE_HEADING_RE = re.compile(r"^EXERCISE\s+(\d+\.\d+)", re.IGNORECASE)
SUMMARY_HEADING_RE = re.compile(r"^(\d+\.\d+\s+)?SUMMARY\b", re.IGNORECASE)
EXAMPLE_START_RE = re.compile(r"^Example\s+(\d+)\s*[:.]", re.IGNORECASE)


@dataclass
class StructuredBlock:
    chapter: str
    section: str
    page: int
    kind: str  # explanation | worked example | exercise question | end-of-chapter summary or exercise
    content: str


def _classify_line_kind(line: str, current_section: str, current_kind: str) -> str:
    if SUMMARY_HEADING_RE.match(line):
        return "end-of-chapter summary or exercise"
    if EXERCISE_HEADING_RE.match(line):
        return "exercise question"
    if EXAMPLE_START_RE.match(line):
        return "worked example"
    if SECTION_HEADING_RE.match(line):
        if "summary" in line.lower():
            return "end-of-chapter summary or exercise"
        return "explanation"
    if "summary" in current_section.lower():
        return "end-of-chapter summary or exercise"
    return current_kind


def parse_chapter_structure(pages: List[ExtractedPage], chapter_name: str) -> List[StructuredBlock]:
    blocks: List[StructuredBlock] = []
    current_section = f"{chapter_name} - Introduction"
    current_kind = "explanation"

    for page in pages:
        cleaned = clean_page_lines(page.lines, chapter_name)
        if not cleaned:
            continue
        lines = cleaned.splitlines()
        buffer: List[str] = []

        def flush_buffer() -> None:
            if buffer:
                text = "\n".join(buffer).strip()
                if len(text) >= 20:
                    blocks.append(
                        StructuredBlock(
                            chapter=chapter_name,
                            section=current_section,
                            page=page.printed_page,
                            kind=current_kind,
                            content=text,
                        )
                    )
                buffer.clear()

        for line in lines:
            sec_match = SECTION_HEADING_RE.match(line)
            ex_match = EXERCISE_HEADING_RE.match(line)
            sum_match = SUMMARY_HEADING_RE.match(line)
            eg_match = EXAMPLE_START_RE.match(line)

            if sec_match:
                flush_buffer()
                sec_num, sec_title = sec_match.group(1), sec_match.group(2).strip()
                current_section = f"{sec_num} {sec_title}"
                current_kind = "end-of-chapter summary or exercise" if "summary" in sec_title.lower() else "explanation"
                buffer.append(line)
            elif sum_match:
                flush_buffer()
                current_section = "Summary"
                current_kind = "end-of-chapter summary or exercise"
                buffer.append(line)
            elif ex_match:
                flush_buffer()
                current_section = f"Exercise {ex_match.group(1)}"
                current_kind = "exercise question"
                buffer.append(line)
            elif eg_match:
                flush_buffer()
                current_kind = "worked example"
                buffer.append(line)
            else:
                # If we were in a worked example and hit Solution/end, stay worked example until next section/exercise
                current_kind = _classify_line_kind(line, current_section, current_kind)
                buffer.append(line)

        flush_buffer()

    return blocks
