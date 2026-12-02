"""Ingestion and chapter listing routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import NCERT_CHAPTERS, get_settings
from app.db import ChunkModel, DocumentModel, TextbookQuestionModel, get_db
from app.schemas import ChapterInfo, IngestionRunRequest, IngestionStatusResponse
from app.services.ingestion_service import run_ingestion

router = APIRouter(prefix="/api", tags=["ingestion"])


@router.post("/ingestion/run", response_model=IngestionStatusResponse)
def trigger_ingestion(payload: IngestionRunRequest = IngestionRunRequest(), db: Session = Depends(get_db)):
    settings = get_settings()
    strategies = [
        {
            "strategy": payload.strategy or "A",
            "chunk_size": payload.chunk_size or settings.chunk_size_tokens,
            "overlap": payload.chunk_overlap or settings.chunk_overlap_tokens,
        }
    ]
    if payload.chunk_size is None and payload.chunk_overlap is None:
        strategies.append({"strategy": "B", "chunk_size": 500, "overlap": 100})
    return run_ingestion(db, force=payload.force, strategies=strategies)


@router.get("/chapters", response_model=list[ChapterInfo])
def get_chapters(db: Session = Depends(get_db)):
    docs = {d.chapter: d for d in db.query(DocumentModel).all()}
    result = []
    for ch in NCERT_CHAPTERS:
        doc = docs.get(ch["name"])
        chunk_count = (
            db.query(ChunkModel)
            .filter(ChunkModel.chapter == ch["name"], ChunkModel.strategy == "A")
            .count()
            if doc
            else 0
        )
        tbq_count = (
            db.query(TextbookQuestionModel)
            .filter(TextbookQuestionModel.chapter == ch["name"])
            .count()
            if doc
            else 0
        )
        result.append(
            ChapterInfo(
                number=ch["number"],
                code=ch["code"],
                name=ch["name"],
                ingested=doc is not None,
                chunk_count=chunk_count,
                textbook_question_count=tbq_count,
            )
        )
    return result
