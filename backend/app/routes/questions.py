"""Question-level teacher review routes: lock, regenerate, refine, edit, delete."""

import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import QuestionModel, get_db
from app.schemas import LockRequest, QuestionEditRequest, QuestionOut, RefineRequest
from app.security import generic_error_message, scrub_model_leaks
from app.services.question_service import (
    refine_single_question,
    regenerate_single_question,
    serialize_question,
    toggle_question_lock,
)
from app.validation.answer_check import verify_math_answer

router = APIRouter(prefix="/api/questions", tags=["questions"])


@router.post("/{question_id}/lock", response_model=QuestionOut)
def lock_question(question_id: str, payload: LockRequest = LockRequest(), db: Session = Depends(get_db)):
    try:
        return toggle_question_lock(db, question_id, payload.is_locked)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/{question_id}/regenerate", response_model=QuestionOut)
def regenerate_question(question_id: str, db: Session = Depends(get_db)):
    try:
        return regenerate_single_question(db, question_id)
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError:
        raise HTTPException(status_code=503, detail=generic_error_message())


@router.post("/{question_id}/refine", response_model=QuestionOut)
def refine_question(question_id: str, payload: RefineRequest, db: Session = Depends(get_db)):
    try:
        return refine_single_question(db, question_id, payload.instruction)
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError:
        raise HTTPException(status_code=503, detail=generic_error_message())


@router.patch("/{question_id}", response_model=QuestionOut)
def edit_question(question_id: str, payload: QuestionEditRequest, db: Session = Depends(get_db)):
    q = db.query(QuestionModel).filter(QuestionModel.question_id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")

    if payload.question_text is not None:
        q.question_text = scrub_model_leaks(payload.question_text)
    if payload.options is not None:
        q.options_json = json.dumps([scrub_model_leaks(o) for o in payload.options])
    if payload.correct_answer is not None:
        q.correct_answer = scrub_model_leaks(payload.correct_answer)
    if payload.marks is not None:
        q.marks = int(payload.marks)
    if payload.solution_steps is not None and q.answer:
        q.answer.solution_steps_json = json.dumps([scrub_model_leaks(s) for s in payload.solution_steps])

    if q.validation:
        ans_res = verify_math_answer(
            chapter=q.chapter,
            question_text=q.question_text,
            correct_answer=q.correct_answer,
            options=json.loads(q.options_json or "[]"),
            question_type=q.question_type,
        )
        q.validation.answer_check = ans_res["status"]
        details = json.loads(q.validation.details_json or "{}")
        details["answer"] = ans_res
        q.validation.details_json = json.dumps(details)

    db.commit()
    db.refresh(q)
    return serialize_question(q)


@router.delete("/{question_id}")
def delete_question(question_id: str, db: Session = Depends(get_db)):
    q = db.query(QuestionModel).filter(QuestionModel.question_id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")
    db.delete(q)
    db.commit()
    return {"deleted": True, "question_id": question_id}
