"""PDF export module generating separate Question Paper and Answer Key PDFs via ReportLab.

Security guarantee: PDF metadata never contains AI provider or model identifiers.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from app.security import scrub_model_leaks

_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_UNICODE_READY = False


def _register_unicode_fonts() -> Tuple[str, str, bool]:
    global _FONT_REGULAR, _FONT_BOLD, _UNICODE_READY
    if _UNICODE_READY:
        return _FONT_REGULAR, _FONT_BOLD, True

    candidates = [
        (r"C:\Windows\Fonts\seguisym.ttf", r"C:\Windows\Fonts\seguisym.ttf"),
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        (r"C:\Windows\Fonts\calibri.ttf", r"C:\Windows\Fonts\calibrib.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for reg_path, bold_path in candidates:
        if Path(reg_path).exists() and Path(bold_path).exists():
            try:
                pdfmetrics.registerFont(TTFont("VidhyaSans", reg_path))
                pdfmetrics.registerFont(TTFont("VidhyaSans-Bold", bold_path))
                _FONT_REGULAR = "VidhyaSans"
                _FONT_BOLD = "VidhyaSans-Bold"
                _UNICODE_READY = True
                return _FONT_REGULAR, _FONT_BOLD, True
            except Exception:
                continue
    return _FONT_REGULAR, _FONT_BOLD, False


def _safe_text(text: str, unicode_ready: bool) -> str:
    cleaned = scrub_model_leaks(str(text or ""))
    if not unicode_ready:
        replacements = {
            "²": "^2",
            "³": "^3",
            "ⁿ": "^n",
            "≤": "<=",
            "≥": ">=",
            "≠": "!=",
            "π": "pi",
            "θ": "theta",
            "√": "sqrt",
            "Δ": "Delta",
            "∠": "angle ",
            "×": "x",
            "÷": "/",
            "−": "-",
        }
        for k, v in replacements.items():
            cleaned = cleaned.replace(k, v)
    return escape(cleaned)


def _build_styles(font_regular: str, font_bold: str) -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "header_title": ParagraphStyle(
            "HeaderTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=15,
            leading=19,
            alignment=1,
            spaceAfter=4,
            textColor=colors.HexColor("#0F172A"),
        ),
        "header_sub": ParagraphStyle(
            "HeaderSub",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=11,
            leading=15,
            alignment=1,
            spaceAfter=2,
            textColor=colors.HexColor("#1E293B"),
        ),
        "meta": ParagraphStyle(
            "Meta",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=9.5,
            leading=13,
            spaceAfter=3,
            textColor=colors.HexColor("#334155"),
        ),
        "section": ParagraphStyle(
            "Section",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=11.5,
            leading=15,
            spaceBefore=10,
            spaceAfter=5,
            textColor=colors.HexColor("#0F172A"),
        ),
        "question": ParagraphStyle(
            "Question",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=10,
            leading=14,
            spaceBefore=4,
            spaceAfter=3,
            textColor=colors.HexColor("#0F172A"),
        ),
        "option": ParagraphStyle(
            "Option",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=9.5,
            leading=13,
            leftIndent=14,
            spaceAfter=1.5,
            textColor=colors.HexColor("#1E293B"),
        ),
        "source": ParagraphStyle(
            "Source",
            parent=base["Normal"],
            fontName=font_regular,
            fontSize=8.5,
            leading=11,
            leftIndent=14,
            spaceAfter=6,
            textColor=colors.HexColor("#475569"),
        ),
    }


def generate_paper_pdfs(
    paper: Dict[str, Any],
    template: Dict[str, Any],
    output_dir: Path,
    filename_prefix: str = "",
) -> Tuple[Path, Path]:
    """Generate Question Paper PDF and separate Answer Key PDF."""
    output_dir.mkdir(parents=True, exist_ok=True)
    font_reg, font_bold, unicode_ready = _register_unicode_fonts()
    styles = _build_styles(font_reg, font_bold)

    prefix = f"{filename_prefix}_" if filename_prefix else ""
    qp_path = output_dir / f"{prefix}question_paper.pdf"
    ak_path = output_dir / f"{prefix}answer_key.pdf"

    school = _safe_text(paper.get("school_name") or "Vidhya Model Public School", unicode_ready)
    exam_name = _safe_text(paper.get("exam_name") or template.get("name", "Mathematics Examination"), unicode_ready)
    time_allowed = _safe_text(template.get("time_allowed", "3 Hours"), unicode_ready)
    total_marks = int(paper.get("total_marks", template.get("total_marks", 0)))
    questions: List[Dict[str, Any]] = paper.get("questions", [])

    # --- PDF 1: Question Paper ---
    qp_doc = SimpleDocTemplate(
        str(qp_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Class 10 Mathematics - {exam_name}",
        author="Vidhya Assessment Engine",
        subject="NCERT Class 10 Mathematics Question Paper",
        creator="Vidhya Assessment Engine",
    )
    qp_story: List[Any] = [
        Paragraph(school, styles["header_title"]),
        Paragraph(f"Class X — Mathematics | {exam_name}", styles["header_sub"]),
        Paragraph(
            f"<b>Time Allowed:</b> {time_allowed} &nbsp;&nbsp;&nbsp;&nbsp; <b>Maximum Marks:</b> {total_marks}",
            styles["header_sub"],
        ),
        Spacer(1, 4),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1")),
        Spacer(1, 4),
        Paragraph("<b>General Instructions:</b>", styles["meta"]),
    ]
    for idx, instr in enumerate(template.get("instructions", []), start=1):
        qp_story.append(Paragraph(f"{idx}. {_safe_text(instr, unicode_ready)}", styles["meta"]))
    qp_story.append(Spacer(1, 4))
    qp_story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#E2E8F0")))

    sections_meta = {s["name"]: s.get("title", f"Section {s['name']}") for s in template.get("sections", [])}
    current_section = None
    for q_idx, q in enumerate(questions, start=1):
        sec = q.get("section", "A")
        if sec != current_section:
            current_section = sec
            sec_title = _safe_text(sections_meta.get(sec, f"Section {sec}"), unicode_ready)
            qp_story.append(Paragraph(sec_title, styles["section"]))

        q_text = _safe_text(q.get("question_text", ""), unicode_ready)
        marks = int(q.get("marks", 0))
        qp_story.append(
            Paragraph(f"<b>Q{q_idx}.</b> {q_text} &nbsp; <b>[{marks} Mark{'s' if marks != 1 else ''}]</b>", styles["question"])
        )

        for opt in q.get("options", []) or []:
            qp_story.append(Paragraph(_safe_text(opt, unicode_ready), styles["option"]))

        for sq in q.get("sub_questions", []) or []:
            lbl = _safe_text(sq.get("label", ""), unicode_ready)
            prm = _safe_text(sq.get("prompt", ""), unicode_ready)
            sqm = int(sq.get("marks", 1))
            qp_story.append(Paragraph(f"{lbl} {prm} <b>[{sqm}m]</b>", styles["option"]))

        qp_story.append(Spacer(1, 4))

    qp_doc.build(qp_story)

    # --- PDF 2: Separate Answer Key ---
    ak_doc = SimpleDocTemplate(
        str(ak_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Answer Key - Class 10 Mathematics - {exam_name}",
        author="Vidhya Assessment Engine",
        subject="NCERT Class 10 Mathematics Answer Key and Marking Scheme",
        creator="Vidhya Assessment Engine",
    )
    ak_story: List[Any] = [
        Paragraph(f"{school} — Marking Scheme &amp; Answer Key", styles["header_title"]),
        Paragraph(f"Class X — Mathematics | {exam_name} | Total Marks: {total_marks}", styles["header_sub"]),
        Spacer(1, 6),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1")),
        Spacer(1, 6),
    ]

    for q_idx, q in enumerate(questions, start=1):
        marks = int(q.get("marks", 0))
        ans = _safe_text(q.get("correct_answer", ""), unicode_ready)
        ch = _safe_text(q.get("chapter", ""), unicode_ready)
        sec_ref = _safe_text(q.get("section_ref", ""), unicode_ready)
        pg = int(q.get("source_page", 0))
        ak_story.append(
            Paragraph(
                f"<b>Q{q_idx} (Section {_safe_text(q.get('section', ''), unicode_ready)} — {marks} Marks):</b> Answer: <b>{ans}</b>",
                styles["question"],
            )
        )
        for s_idx, step in enumerate(q.get("solution_steps", []) or [], start=1):
            ak_story.append(Paragraph(f"Step {s_idx}: {_safe_text(step, unicode_ready)}", styles["option"]))

        scheme = q.get("marking_scheme", []) or []
        if scheme:
            scheme_parts = [f"{_safe_text(m.get('step', ''), unicode_ready)} ({m.get('marks', 0)}m)" for m in scheme]
            ak_story.append(Paragraph(f"<i>Marking Scheme:</i> {' | '.join(scheme_parts)}", styles["option"]))

        ak_story.append(Paragraph(f"NCERT Source: {ch} | {sec_ref} | Page {pg}", styles["source"]))

    ak_doc.build(ak_story)
    return qp_path, ak_path
