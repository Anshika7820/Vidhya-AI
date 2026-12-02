"""Question paper generation, validation, locking, regeneration, and refinement services."""

import json
import time
import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import (
    AnswerModel,
    LockModel,
    PaperModel,
    QuestionModel,
    RagTraceModel,
    TextbookQuestionModel,
    ValidationModel,
)
from app.generation.question_generator import (
    generate_question_candidate,
    refine_question_candidate,
)
from app.rag.retriever import retrieve_passages
from app.security import check_refine_instruction_safety, generic_error_message, scrub_model_leaks
from app.services.ai_health_service import record_ai_event
from app.services.template_service import expand_template_to_slots, get_template
from app.validation.engine import validate_generated_question
from app.validation.marks_check import validate_paper_totals

CHAPTER_CONCEPT_HINTS = {
    "Quadratic Equations": [
        "standard form quadratic equation",
        "roots by factorisation",
        "quadratic formula discriminant",
        "nature of roots equal distinct",
        "quadratic word problem age speed area",
    ],
    "Arithmetic Progressions": [
        "common difference first term AP",
        "nth term of an arithmetic progression",
        "sum of first n terms of AP",
        "real life AP savings seating arrangement",
    ],
    "Triangles": [
        "basic proportionality theorem Thales theorem",
        "similarity criteria AAA SAS SSS triangles",
        "ratio of areas of similar triangles",
        "Pythagoras theorem right triangle application",
    ],
}


def _slot_retrieval_query(slot: Dict[str, Any], target_chapter: str, slot_idx: int) -> str:
    hints = CHAPTER_CONCEPT_HINTS.get(target_chapter, [f"{target_chapter} concept"])
    hint = hints[slot_idx % len(hints)]
    return (
        f"Class 10 Maths {target_chapter}: {hint} for {slot['difficulty']} "
        f"{slot['type']} question worth {slot['marks']} marks"
    )


def _load_chapter_tb_questions(db: Session, chapters: List[str]) -> Optional[List[Dict[str, Any]]]:
    """Use fast ChromaDB textbook-question index when populated; fall back to SQLite for isolated tests."""
    try:
        from app.rag.vector_store import get_textbook_questions_collection

        if get_textbook_questions_collection().count() > 0:
            return None
    except Exception:
        pass

    rows = (
        db.query(TextbookQuestionModel)
        .filter(TextbookQuestionModel.chapter.in_(chapters))
        .all()
    )
    return [
        {
            "question_text": r.question_text,
            "chapter": r.chapter,
            "source_page": r.source_page,
            "question_number": r.question_number,
        }
        for r in rows
    ]


def serialize_question(q: QuestionModel) -> Dict[str, Any]:
    val = q.validation
    ans = q.answer
    lock = q.lock
    return {
        "question_id": q.question_id,
        "paper_id": q.paper_id,
        "slot_id": q.slot_id,
        "slot_order": q.slot_order,
        "section": q.section,
        "question_type": q.question_type,
        "marks": q.marks,
        "difficulty": q.difficulty,
        "chapter": q.chapter,
        "section_ref": q.section_ref,
        "source_page": q.source_page,
        "source_excerpt": q.source_excerpt,
        "question_text": q.question_text,
        "options": json.loads(q.options_json or "[]"),
        "sub_questions": json.loads(q.sub_questions_json or "[]"),
        "correct_answer": q.correct_answer,
        "solution_steps": json.loads(ans.solution_steps_json or "[]") if ans else [],
        "marking_scheme": json.loads(ans.marking_scheme_json or "[]") if ans else [],
        "concept_id": q.concept_id,
        "status": q.status,
        "is_locked": bool(lock.is_locked) if lock else False,
        "validation": (
            {
                "originality_check": val.originality_check,
                "duplicate_concept_check": val.duplicate_concept_check,
                "chapter_check": val.chapter_check,
                "marks_check": val.marks_check,
                "answer_check": val.answer_check,
                "source_check": val.source_check,
                "overall_status": val.overall_status,
                "details": json.loads(val.details_json or "{}"),
            }
            if val
            else None
        ),
    }


def serialize_paper(db: Session, paper: PaperModel) -> Dict[str, Any]:
    tpl = get_template(db, paper.template_id) or {"name": paper.template_id, "total_marks": paper.total_marks, "sections": []}
    dist = json.loads(paper.distribution_json or "{}") or None
    serialized_qs = [serialize_question(q) for q in paper.questions]
    marks_summary = validate_paper_totals(serialized_qs, tpl, dist)
    return {
        "paper_id": paper.paper_id,
        "school_name": paper.school_name,
        "exam_name": paper.exam_name,
        "template_id": paper.template_id,
        "template_name": tpl["name"],
        "selected_chapters": json.loads(paper.selected_chapters_json or "[]"),
        "difficulty": paper.difficulty,
        "total_marks": marks_summary["actual_total"] if serialized_qs else paper.total_marks,
        "marks_validated": bool(marks_summary["passed"]),
        "status": paper.status,
        "questions": serialized_qs,
    }


def create_paper_record(
    db: Session,
    template_id: str,
    selected_chapters: List[str],
    difficulty: str,
    school_name: str = "",
    exam_name: str = "Class 10 Mathematics Examination",
    distribution: Optional[Dict[str, int]] = None,
) -> PaperModel:
    tpl = get_template(db, template_id)
    if not tpl:
        raise ValueError(f"Template '{template_id}' not found.")

    total_marks = int(tpl["total_marks"])
    if tpl.get("configurable_question_count") and distribution:
        total_marks = sum(int(v) for v in distribution.values())

    paper = PaperModel(
        paper_id=f"ppr_{uuid.uuid4().hex[:10]}",
        school_name=school_name,
        exam_name=exam_name,
        template_id=template_id,
        selected_chapters_json=json.dumps(selected_chapters),
        difficulty=difficulty,
        distribution_json=json.dumps(distribution or {}),
        total_marks=total_marks,
        status="created",
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)
    return paper


def _record_rag_trace(
    db: Session,
    paper_id: str,
    question_id: str,
    slot_id: str,
    operation: str,
    selected_chapters: List[str],
    retrieval_query: str,
    passages: List[Dict[str, Any]],
    context_passed: bool,
    source_chunk_ids: List[str],
    generation_mode: str,
    generation_status: str,
    validation: Dict[str, Any],
    latency_ms: float,
) -> None:
    compact_chunks = [
        {
            "chunk_id": p.get("chunk_id", ""),
            "chapter": p.get("chapter", ""),
            "section": p.get("section", ""),
            "page": int(p.get("page", 0)),
            "kind": p.get("kind", ""),
            "score": float(p.get("score", 0.0)),
            "excerpt": scrub_model_leaks((p.get("content", "") or "")[:220]),
        }
        for p in passages
    ]
    preview = "\n---\n".join(
        f"[{c['chapter']} | {c['section']} | p.{c['page']}] {c['excerpt']}"
        for c in compact_chunks[:3]
    )
    val_summary = {
        "originality_check": validation.get("originality_check"),
        "duplicate_concept_check": validation.get("duplicate_concept_check"),
        "chapter_check": validation.get("chapter_check"),
        "marks_check": validation.get("marks_check"),
        "answer_check": validation.get("answer_check"),
        "source_check": validation.get("source_check"),
        "overall_status": validation.get("overall_status"),
    }
    db.add(
        RagTraceModel(
            trace_id=f"GEN_{uuid.uuid4().hex[:10].upper()}",
            paper_id=paper_id,
            question_id=question_id,
            slot_id=slot_id,
            operation=operation,
            selected_chapters_json=json.dumps(selected_chapters),
            retrieval_query=retrieval_query,
            retrieved_chunks_json=json.dumps(compact_chunks),
            context_passed_to_ai=context_passed,
            context_preview=preview,
            source_chunk_ids_json=json.dumps(source_chunk_ids),
            generation_mode=generation_mode,
            generation_status=generation_status,
            validation_summary_json=json.dumps(val_summary),
            latency_ms=round(float(latency_ms), 2),
        )
    )


def _generate_and_validate_for_slot(
    db: Session,
    paper: PaperModel,
    slot: Dict[str, Any],
    selected_chapters: List[str],
    existing_questions: List[Dict[str, Any]],
    tb_questions: Optional[List[Dict[str, Any]]],
    max_attempts: int = 2,
    operation: str = "generate",
    passage_cache: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    settings = get_settings()
    gen_mode = "mock" if settings.ai_mock_mode else "live"
    t0 = time.perf_counter()

    target_chapter = selected_chapters[(slot["slot_order"] - 1) % len(selected_chapters)]
    query = _slot_retrieval_query(slot, target_chapter, slot["slot_order"])
    if passage_cache is not None and query in passage_cache:
        passages = passage_cache[query]
    else:
        passages = retrieve_passages(
            query=query,
            selected_chapters=selected_chapters,
            top_k=5,
            strategy="A",
            preferred_kinds=["explanation", "worked example"],
        )
        if passage_cache is not None:
            passage_cache[query] = passages

    if not passages:
        elapsed = (time.perf_counter() - t0) * 1000.0
        val_obj = {
            "originality_check": "failed",
            "duplicate_concept_check": "failed",
            "chapter_check": "passed",
            "marks_check": "passed",
            "answer_check": "failed",
            "source_check": "failed",
            "overall_status": "rejected",
            "matched_chunk_id": "",
            "details": {
                "source": {
                    "status": "failed",
                    "reason": "Unable to generate a supported question for this slot from the selected chapters.",
                }
            },
        }
        return {
            "candidate": {
                "question": "Unable to generate a supported question for this slot from the selected chapters.",
                "question_type": slot["type"],
                "marks": slot["marks"],
                "difficulty": slot["difficulty"],
                "chapter": target_chapter,
                "section": "",
                "page": 0,
                "options": [],
                "sub_questions": [],
                "correct_answer": "",
                "solution_steps": [],
                "marking_scheme": [],
                "concept_id": "",
            },
            "validation": val_obj,
            "status": "unsupported",
            "source_excerpt": "",
            "trace_meta": {
                "operation": operation,
                "query": query,
                "passages": [],
                "context_passed": False,
                "source_chunk_ids": [],
                "generation_mode": gen_mode,
                "latency_ms": elapsed,
            },
        }

    existing_concepts = [q.get("concept_id", "") for q in existing_questions if q.get("concept_id")]
    retry_feedback: Optional[str] = None
    last_candidate: Dict[str, Any] = {}
    last_validation: Dict[str, Any] = {}

    for _attempt in range(max_attempts):
        try:
            candidate = generate_question_candidate(
                slot=slot,
                passages=passages,
                existing_concepts=existing_concepts,
                retry_feedback=retry_feedback,
            )
            record_ai_event(db, mode=gen_mode, success=True, latency_ms=(time.perf_counter() - t0) * 1000.0)
        except Exception:
            record_ai_event(
                db,
                mode=gen_mode,
                success=False,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                error_category="generation_failed",
            )
            raise

        validation = validate_generated_question(
            candidate=candidate,
            slot=slot,
            selected_chapters=selected_chapters,
            existing_questions=existing_questions,
            retrieved_passages=passages,
            textbook_questions=tb_questions,
        )
        last_candidate = candidate
        last_validation = validation
        if validation["overall_status"] != "rejected":
            break

        reasons = [
            f"{k}: {v.get('reason')}"
            for k, v in validation["details"].items()
            if v.get("status") == "failed"
        ]
        retry_feedback = "; ".join(reasons)

    elapsed = (time.perf_counter() - t0) * 1000.0
    matched_chunk_id = last_validation.get("matched_chunk_id", "")
    excerpt = next(
        (p["content"][:280] for p in passages if p.get("chunk_id") == matched_chunk_id),
        passages[0]["content"][:280],
    )
    status = "generated" if last_validation.get("overall_status") != "rejected" else "failed"
    src_ids = [matched_chunk_id] if matched_chunk_id else [p["chunk_id"] for p in passages[:1]]
    return {
        "candidate": last_candidate,
        "validation": last_validation,
        "status": status,
        "source_excerpt": excerpt,
        "trace_meta": {
            "operation": operation,
            "query": query,
            "passages": passages,
            "context_passed": True,
            "source_chunk_ids": src_ids,
            "generation_mode": gen_mode,
            "latency_ms": elapsed,
        },
    }


def _persist_slot_result(
    db: Session,
    paper_id: str,
    slot: Dict[str, Any],
    result: Dict[str, Any],
    existing_row: Optional[QuestionModel] = None,
) -> QuestionModel:
    cand = result["candidate"]
    val = result["validation"]

    if existing_row is None:
        qid = f"q_{uuid.uuid4().hex[:10]}"
        q_row = QuestionModel(
            question_id=qid,
            paper_id=paper_id,
            slot_id=slot["slot_id"],
            slot_order=slot["slot_order"],
            section=slot["section"],
            question_type=cand.get("question_type", slot["type"]),
            marks=int(cand.get("marks", slot["marks"])),
            difficulty=cand.get("difficulty", slot["difficulty"]),
            chapter=cand.get("chapter", ""),
            section_ref=cand.get("section", ""),
            source_page=int(cand.get("page", 0) or 0),
            source_chunk_id=val.get("matched_chunk_id", ""),
            source_excerpt=result.get("source_excerpt", ""),
            question_text=cand.get("question", ""),
            options_json=json.dumps(cand.get("options", []) or []),
            sub_questions_json=json.dumps(cand.get("sub_questions", []) or []),
            correct_answer=str(cand.get("correct_answer", "")),
            concept_id=str(cand.get("concept_id", "")),
            status=result["status"],
        )
        db.add(q_row)
        db.flush()
        db.add(
            AnswerModel(
                answer_id=f"ans_{uuid.uuid4().hex[:10]}",
                question_id=qid,
                solution_steps_json=json.dumps(cand.get("solution_steps", []) or []),
                marking_scheme_json=json.dumps(cand.get("marking_scheme", []) or []),
            )
        )
        db.add(
            ValidationModel(
                validation_id=f"val_{uuid.uuid4().hex[:10]}",
                question_id=qid,
                originality_check=val["originality_check"],
                duplicate_concept_check=val["duplicate_concept_check"],
                chapter_check=val["chapter_check"],
                marks_check=val["marks_check"],
                answer_check=val["answer_check"],
                source_check=val["source_check"],
                overall_status=val["overall_status"],
                details_json=json.dumps(val.get("details", {})),
            )
        )
        db.add(
            LockModel(
                lock_id=f"lck_{uuid.uuid4().hex[:10]}",
                question_id=qid,
                is_locked=False,
            )
        )
        tmeta = result.get("trace_meta")
        if tmeta:
            _record_rag_trace(
                db=db,
                paper_id=paper_id,
                question_id=qid,
                slot_id=slot["slot_id"],
                operation=tmeta.get("operation", "generate"),
                selected_chapters=slot.get("allowed_chapters", []),
                retrieval_query=tmeta.get("query", ""),
                passages=tmeta.get("passages", []),
                context_passed=bool(tmeta.get("context_passed", False)),
                source_chunk_ids=tmeta.get("source_chunk_ids", []),
                generation_mode=tmeta.get("generation_mode", "live"),
                generation_status=result["status"],
                validation=val,
                latency_ms=tmeta.get("latency_ms", 0.0),
            )
        return q_row

    # Update ONLY this existing question row and its answer/validation
    existing_row.chapter = cand.get("chapter", existing_row.chapter)
    existing_row.section_ref = cand.get("section", existing_row.section_ref)
    existing_row.source_page = int(cand.get("page", 0) or 0)
    existing_row.source_chunk_id = val.get("matched_chunk_id", "")
    existing_row.source_excerpt = result.get("source_excerpt", "")
    existing_row.question_text = cand.get("question", "")
    existing_row.options_json = json.dumps(cand.get("options", []) or [])
    existing_row.sub_questions_json = json.dumps(cand.get("sub_questions", []) or [])
    existing_row.correct_answer = str(cand.get("correct_answer", ""))
    existing_row.concept_id = str(cand.get("concept_id", ""))
    existing_row.status = result["status"]

    if existing_row.answer:
        existing_row.answer.solution_steps_json = json.dumps(cand.get("solution_steps", []) or [])
        existing_row.answer.marking_scheme_json = json.dumps(cand.get("marking_scheme", []) or [])
    if existing_row.validation:
        existing_row.validation.originality_check = val["originality_check"]
        existing_row.validation.duplicate_concept_check = val["duplicate_concept_check"]
        existing_row.validation.chapter_check = val["chapter_check"]
        existing_row.validation.marks_check = val["marks_check"]
        existing_row.validation.answer_check = val["answer_check"]
        existing_row.validation.source_check = val["source_check"]
        existing_row.validation.overall_status = val["overall_status"]
        existing_row.validation.details_json = json.dumps(val.get("details", {}))
    tmeta = result.get("trace_meta")
    if tmeta:
        _record_rag_trace(
            db=db,
            paper_id=paper_id,
            question_id=existing_row.question_id,
            slot_id=slot["slot_id"],
            operation=tmeta.get("operation", "regenerate"),
            selected_chapters=slot.get("allowed_chapters", []),
            retrieval_query=tmeta.get("query", ""),
            passages=tmeta.get("passages", []),
            context_passed=bool(tmeta.get("context_passed", False)),
            source_chunk_ids=tmeta.get("source_chunk_ids", []),
            generation_mode=tmeta.get("generation_mode", "live"),
            generation_status=result["status"],
            validation=val,
            latency_ms=tmeta.get("latency_ms", 0.0),
        )
    return existing_row


def generate_full_paper(db: Session, paper_id: str) -> Dict[str, Any]:
    paper = db.query(PaperModel).filter(PaperModel.paper_id == paper_id).first()
    if not paper:
        raise ValueError("Paper not found.")

    tpl = get_template(db, paper.template_id)
    if not tpl:
        raise ValueError("Template not found.")

    selected_chapters = json.loads(paper.selected_chapters_json or "[]")
    dist = json.loads(paper.distribution_json or "{}") or None
    slots = expand_template_to_slots(tpl, selected_chapters, paper.difficulty, dist)

    # Clear existing unlocked questions on initial fresh generation
    db.query(QuestionModel).filter(QuestionModel.paper_id == paper_id).delete()
    db.commit()

    tb_questions = _load_chapter_tb_questions(db, selected_chapters)
    accepted_so_far: List[Dict[str, Any]] = []
    passage_cache: Dict[str, List[Dict[str, Any]]] = {}

    for slot in slots:
        res = _generate_and_validate_for_slot(
            db=db,
            paper=paper,
            slot=slot,
            selected_chapters=selected_chapters,
            existing_questions=accepted_so_far,
            tb_questions=tb_questions,
            passage_cache=passage_cache,
        )
        q_row = _persist_slot_result(db, paper.paper_id, slot, res)
        db.flush()
        accepted_so_far.append(
            {
                "slot_id": slot["slot_id"],
                "concept_id": q_row.concept_id,
                "question_text": q_row.question_text,
                "embedding": res.get("validation", {}).get("question_embedding"),
            }
        )

    paper.status = "generated"
    db.commit()
    db.refresh(paper)
    return serialize_paper(db, paper)


def toggle_question_lock(db: Session, question_id: str, is_locked: Optional[bool] = None) -> Dict[str, Any]:
    q = db.query(QuestionModel).filter(QuestionModel.question_id == question_id).first()
    if not q:
        raise ValueError("Question not found.")
    if not q.lock:
        q.lock = LockModel(lock_id=f"lck_{uuid.uuid4().hex[:10]}", question_id=q.question_id, is_locked=False)
        db.add(q.lock)
    q.lock.is_locked = (not q.lock.is_locked) if is_locked is None else bool(is_locked)
    db.commit()
    db.refresh(q)
    return serialize_question(q)


def regenerate_single_question(db: Session, question_id: str) -> Dict[str, Any]:
    q = db.query(QuestionModel).filter(QuestionModel.question_id == question_id).first()
    if not q:
        raise ValueError("Question not found.")
    if q.lock and q.lock.is_locked:
        raise PermissionError("Question is locked. Unlock it before regenerating.")

    paper = q.paper
    selected_chapters = json.loads(paper.selected_chapters_json or "[]")
    tpl = get_template(db, paper.template_id) or {}
    sub_marks = None
    for sec in tpl.get("sections", []):
        if sec["name"] == q.section and q.question_type == "case_based":
            sub_marks = sec.get("sub_question_marks")

    slot = {
        "slot_id": q.slot_id,
        "slot_order": q.slot_order,
        "section": q.section,
        "type": q.question_type,
        "marks": q.marks,
        "difficulty": q.difficulty,
        "allowed_chapters": selected_chapters,
        "sub_question_marks": sub_marks,
    }
    other_qs = [
        {"slot_id": o.slot_id, "concept_id": o.concept_id, "question_text": o.question_text}
        for o in paper.questions
        if o.question_id != q.question_id
    ]
    tb_questions = _load_chapter_tb_questions(db, selected_chapters)
    res = _generate_and_validate_for_slot(
        db, paper, slot, selected_chapters, other_qs, tb_questions, operation="regenerate"
    )
    _persist_slot_result(db, paper.paper_id, slot, res, existing_row=q)
    db.commit()
    db.refresh(q)
    return serialize_question(q)


def refine_single_question(db: Session, question_id: str, instruction: str) -> Dict[str, Any]:
    safe, cleaned_or_err = check_refine_instruction_safety(instruction)
    if not safe:
        raise PermissionError(cleaned_or_err)

    q = db.query(QuestionModel).filter(QuestionModel.question_id == question_id).first()
    if not q:
        raise ValueError("Question not found.")

    paper = q.paper
    selected_chapters = json.loads(paper.selected_chapters_json or "[]")
    tpl = get_template(db, paper.template_id) or {}
    sub_marks = None
    for sec in tpl.get("sections", []):
        if sec["name"] == q.section and q.question_type == "case_based":
            sub_marks = sec.get("sub_question_marks")

    slot = {
        "slot_id": q.slot_id,
        "slot_order": q.slot_order,
        "section": q.section,
        "type": q.question_type,
        "marks": q.marks,
        "difficulty": q.difficulty,
        "allowed_chapters": selected_chapters,
        "sub_question_marks": sub_marks,
    }
    other_qs = [
        {"slot_id": o.slot_id, "concept_id": o.concept_id, "question_text": o.question_text}
        for o in paper.questions
        if o.question_id != q.question_id
    ]
    other_concepts = [o["concept_id"] for o in other_qs if o.get("concept_id")]

    passages = retrieve_passages(
        query=f"{q.chapter} {cleaned_or_err} {q.question_text[:120]}",
        selected_chapters=selected_chapters,
        top_k=5,
        strategy="A",
    )
    if not passages:
        raise ValueError("Unable to retrieve supporting NCERT passages for the requested refinement.")

    settings = get_settings()
    gen_mode = "mock" if settings.ai_mock_mode else "live"
    t0 = time.perf_counter()

    current_payload = {
        "question": q.question_text,
        "question_type": q.question_type,
        "marks": q.marks,
        "difficulty": q.difficulty,
        "chapter": q.chapter,
        "section": q.section_ref,
        "page": q.source_page,
        "options": json.loads(q.options_json or "[]"),
        "sub_questions": json.loads(q.sub_questions_json or "[]"),
        "correct_answer": q.correct_answer,
        "solution_steps": json.loads(q.answer.solution_steps_json or "[]") if q.answer else [],
        "marking_scheme": json.loads(q.answer.marking_scheme_json or "[]") if q.answer else [],
        "concept_id": q.concept_id,
    }
    tb_questions = _load_chapter_tb_questions(db, selected_chapters)
    try:
        candidate = refine_question_candidate(current_payload, cleaned_or_err, passages, other_concepts)
        record_ai_event(db, mode=gen_mode, success=True, latency_ms=(time.perf_counter() - t0) * 1000.0)
    except Exception:
        record_ai_event(
            db,
            mode=gen_mode,
            success=False,
            latency_ms=(time.perf_counter() - t0) * 1000.0,
            error_category="refine_failed",
        )
        raise

    val = validate_generated_question(
        candidate=candidate,
        slot=slot,
        selected_chapters=selected_chapters,
        existing_questions=other_qs,
        retrieved_passages=passages,
        textbook_questions=tb_questions,
    )
    matched_chunk_id = val.get("matched_chunk_id", "")
    excerpt = next(
        (p["content"][:280] for p in passages if p.get("chunk_id") == matched_chunk_id),
        passages[0]["content"][:280],
    )
    res = {
        "candidate": candidate,
        "validation": val,
        "status": "generated" if val.get("overall_status") != "rejected" else "failed",
        "source_excerpt": excerpt,
        "trace_meta": {
            "operation": "refine",
            "query": f"{q.chapter} {cleaned_or_err} {q.question_text[:120]}",
            "passages": passages,
            "context_passed": True,
            "source_chunk_ids": [matched_chunk_id] if matched_chunk_id else [passages[0]["chunk_id"]],
            "generation_mode": gen_mode,
            "latency_ms": (time.perf_counter() - t0) * 1000.0,
        },
    }
    _persist_slot_result(db, paper.paper_id, slot, res, existing_row=q)
    db.commit()
    db.refresh(q)
    return serialize_question(q)


def regenerate_unlocked_questions(db: Session, paper_id: str) -> Dict[str, Any]:
    paper = db.query(PaperModel).filter(PaperModel.paper_id == paper_id).first()
    if not paper:
        raise ValueError("Paper not found.")

    selected_chapters = json.loads(paper.selected_chapters_json or "[]")
    tpl = get_template(db, paper.template_id) or {}
    tb_questions = _load_chapter_tb_questions(db, selected_chapters)

    locked_qs = [q for q in paper.questions if q.lock and q.lock.is_locked]
    unlocked_qs = [q for q in paper.questions if not (q.lock and q.lock.is_locked)]

    # Keep locked questions completely untouched and seed existing_questions with them
    accepted_context = [
        {"slot_id": q.slot_id, "concept_id": q.concept_id, "question_text": q.question_text}
        for q in locked_qs
    ]

    passage_cache: Dict[str, List[Dict[str, Any]]] = {}
    for q in unlocked_qs:
        sub_marks = None
        for sec in tpl.get("sections", []):
            if sec["name"] == q.section and q.question_type == "case_based":
                sub_marks = sec.get("sub_question_marks")
        slot = {
            "slot_id": q.slot_id,
            "slot_order": q.slot_order,
            "section": q.section,
            "type": q.question_type,
            "marks": q.marks,
            "difficulty": q.difficulty,
            "allowed_chapters": selected_chapters,
            "sub_question_marks": sub_marks,
        }
        res = _generate_and_validate_for_slot(
            db,
            paper,
            slot,
            selected_chapters,
            accepted_context,
            tb_questions,
            operation="regenerate_unlocked",
            passage_cache=passage_cache,
        )
        _persist_slot_result(db, paper.paper_id, slot, res, existing_row=q)
        db.flush()
        accepted_context.append(
            {
                "slot_id": q.slot_id,
                "concept_id": q.concept_id,
                "question_text": q.question_text,
                "embedding": res.get("validation", {}).get("question_embedding"),
            }
        )

    db.commit()
    db.refresh(paper)
    return serialize_paper(db, paper)
