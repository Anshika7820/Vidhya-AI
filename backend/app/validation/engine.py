"""Unified 6-check validation engine orchestrator."""

from typing import Any, Dict, List, Optional

from app.rag.embeddings import embed_texts
from app.validation.answer_check import verify_math_answer
from app.validation.concept_check import check_duplicate_concept
from app.validation.marks_check import check_chapter_allowed, check_slot_marks
from app.validation.originality import check_originality, normalize_for_comparison
from app.validation.source_check import check_source_grounding


def validate_generated_question(
    candidate: Dict[str, Any],
    slot: Dict[str, Any],
    selected_chapters: List[str],
    existing_questions: List[Dict[str, Any]],
    retrieved_passages: List[Dict[str, Any]],
    textbook_questions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Run all 6 mandatory validation checks on a generated question candidate."""
    chapter = candidate.get("chapter", "")
    section_ref = candidate.get("section", "")
    source_page = int(candidate.get("page", 0) or 0)
    question_text = candidate.get("question", "")
    question_type = candidate.get("question_type", "")
    marks = int(candidate.get("marks", 0) or 0)
    options = candidate.get("options", []) or []
    sub_questions = candidate.get("sub_questions", []) or []
    correct_answer = candidate.get("correct_answer", "")
    marking_scheme = candidate.get("marking_scheme", []) or []
    concept_id = candidate.get("concept_id", "")

    # Compute normalized candidate embedding ONCE and share across originality & duplicate checks
    q_emb: Optional[List[float]] = None
    if question_text:
        try:
            q_emb = embed_texts([normalize_for_comparison(question_text)])[0]
        except Exception:
            q_emb = None

    orig_res = check_originality(
        question_text,
        chapter,
        textbook_questions=textbook_questions,
        question_embedding=q_emb,
    )
    dup_res = check_duplicate_concept(
        concept_id,
        question_text,
        existing_questions,
        question_embedding=q_emb,
    )
    chap_res = check_chapter_allowed(chapter, selected_chapters)
    marks_res = check_slot_marks(
        marks=marks,
        expected_marks=slot["marks"],
        question_type=question_type,
        expected_type=slot["type"],
        options=options,
        sub_questions=sub_questions,
        expected_sub_marks=slot.get("sub_question_marks"),
        marking_scheme=marking_scheme,
    )
    ans_res = verify_math_answer(
        chapter=chapter,
        question_text=question_text,
        correct_answer=correct_answer,
        options=options,
        question_type=question_type,
    )
    src_res = check_source_grounding(
        chapter=chapter,
        section_ref=section_ref,
        source_page=source_page,
        retrieved_passages=retrieved_passages,
        question_text=question_text,
    )

    statuses = [
        orig_res["status"],
        dup_res["status"],
        chap_res["status"],
        marks_res["status"],
        ans_res["status"],
        src_res["status"],
    ]

    if "failed" in statuses:
        overall = "rejected"
    elif "flagged" in statuses:
        overall = "needs_review"
    else:
        overall = "approved"

    return {
        "originality_check": orig_res["status"],
        "duplicate_concept_check": dup_res["status"],
        "chapter_check": chap_res["status"],
        "marks_check": marks_res["status"],
        "answer_check": ans_res["status"],
        "source_check": src_res["status"],
        "overall_status": overall,
        "matched_chunk_id": src_res.get("matched_chunk_id", ""),
        "question_embedding": q_emb,
        "details": {
            "originality": orig_res,
            "duplicate_concept": dup_res,
            "chapter": chap_res,
            "marks": marks_res,
            "answer": ans_res,
            "source": src_res,
        },
    }
