"""Extract original NCERT textbook examples and exercise questions for the don't-copy bank."""

from dataclasses import dataclass
import hashlib
import re
from typing import List

from app.ingestion.structure_parser import StructuredBlock

EXERCISE_Q_START = re.compile(r"^(\d{1,2})\.\s+(.+)$")
EXAMPLE_Q_START = re.compile(r"^Example\s+(\d+)\s*[:.]\s*(.+)$", re.IGNORECASE)
SOLUTION_MARKER = re.compile(r"^(Solution|Sol\.?)\s*[:.]?", re.IGNORECASE)


@dataclass
class ExtractedQuestion:
    question_id: str
    chapter: str
    section: str
    source_page: int
    question_number: str
    kind: str
    question_text: str
    normalized_text: str


def normalize_question_text(text: str) -> str:
    t = text.lower().strip()
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"^(example\s+\d+\s*[:.]?\s*|\d{1,2}\.\s*)", "", t)
    return t.strip()


def _stable_qid(chapter: str, page: int, qnum: str, text: str) -> str:
    digest = hashlib.sha256(f"{chapter}|{page}|{qnum}|{text[:120]}".encode("utf-8")).hexdigest()[:16]
    return f"tbq_{digest}"


def extract_textbook_questions(blocks: List[StructuredBlock]) -> List[ExtractedQuestion]:
    questions: List[ExtractedQuestion] = []
    seen_ids = set()

    for block in blocks:
        lines = block.content.splitlines()
        if block.kind == "worked example":
            q_lines: List[str] = []
            q_num = "Example"
            in_q = False
            for line in lines:
                m = EXAMPLE_Q_START.match(line)
                if m:
                    in_q = True
                    q_num = f"Example {m.group(1)}"
                    q_lines.append(m.group(2).strip())
                    continue
                if in_q:
                    if SOLUTION_MARKER.match(line):
                        break
                    q_lines.append(line)
            q_text = " ".join(q_lines).strip()
            if len(q_text) >= 15:
                qid = _stable_qid(block.chapter, block.page, q_num, q_text)
                if qid not in seen_ids:
                    seen_ids.add(qid)
                    questions.append(
                        ExtractedQuestion(
                            question_id=qid,
                            chapter=block.chapter,
                            section=block.section,
                            source_page=block.page,
                            question_number=q_num,
                            kind="worked example",
                            question_text=q_text,
                            normalized_text=normalize_question_text(q_text),
                        )
                    )

        elif block.kind == "exercise question" or "exercise" in block.section.lower():
            current_num = ""
            current_lines: List[str] = []

            def flush_ex_q() -> None:
                if not current_lines:
                    return
                q_text = " ".join(current_lines).strip()
                if len(q_text) >= 15:
                    qid = _stable_qid(block.chapter, block.page, current_num or "Q", q_text)
                    if qid not in seen_ids:
                        seen_ids.add(qid)
                        questions.append(
                            ExtractedQuestion(
                                question_id=qid,
                                chapter=block.chapter,
                                section=block.section,
                                source_page=block.page,
                                question_number=current_num or "Q",
                                kind="exercise question",
                                question_text=q_text,
                                normalized_text=normalize_question_text(q_text),
                            )
                        )
                current_lines.clear()

            for line in lines:
                if re.match(r"^EXERCISE\s+\d+\.\d+", line, re.IGNORECASE):
                    continue
                m = EXERCISE_Q_START.match(line)
                if m:
                    flush_ex_q()
                    current_num = f"Q{m.group(1)}"
                    current_lines.append(m.group(2).strip())
                elif current_lines:
                    current_lines.append(line)
            flush_ex_q()

    return questions
