"""Paper creation, generation, retrieval, and bulk unlocked regeneration routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import PaperModel, get_db
from app.schemas import PaperCreateRequest, PaperOut
from app.security import generic_error_message
from app.services.question_service import (
    create_paper_record,
    generate_full_paper,
    regenerate_unlocked_questions,
    serialize_paper,
)

router = APIRouter(prefix="/api/papers", tags=["papers"])


@router.get("", response_model=list[PaperOut])
def list_papers(db: Session = Depends(get_db)):
    papers = db.query(PaperModel).order_by(PaperModel.created_at.desc()).all()
    return [serialize_paper(db, p) for p in papers]


@router.post("", response_model=PaperOut)
def create_paper(payload: PaperCreateRequest, db: Session = Depends(get_db)):
    try:
        paper = create_paper_record(
            db=db,
            template_id=payload.template_id,
            selected_chapters=payload.selected_chapters,
            difficulty=payload.difficulty,
            school_name=payload.school_name,
            exam_name=payload.exam_name,
            distribution=payload.distribution,
        )
        return serialize_paper(db, paper)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/{paper_id}/generate", response_model=PaperOut)
def generate_paper(paper_id: str, db: Session = Depends(get_db)):
    try:
        return generate_full_paper(db, paper_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI service unavailable or rate-limited. Check AI & RAG Monitoring -> AI Connectivity and try again.",
        )


@router.get("/{paper_id}", response_model=PaperOut)
def get_paper(paper_id: str, db: Session = Depends(get_db)):
    paper = db.query(PaperModel).filter(PaperModel.paper_id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return serialize_paper(db, paper)


@router.post("/{paper_id}/regenerate-unlocked", response_model=PaperOut)
def regenerate_unlocked(paper_id: str, db: Session = Depends(get_db)):
    try:
        return regenerate_unlocked_questions(db, paper_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI service unavailable or rate-limited. Check AI & RAG Monitoring -> AI Connectivity and try again.",
        )
