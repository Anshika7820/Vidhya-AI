"""Service for idempotent NCERT PDF ingestion, chunking, and dual vector-store indexing."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List
import uuid
from sqlalchemy.orm import Session

from app.config import NCERT_CHAPTERS, get_settings
from app.db import ChunkModel, DocumentModel, IngestionHistoryModel, NcertSourceModel, TextbookQuestionModel
from app.ingestion.ncert_auto_fetch import NCERT_PDF_BASE, detect_pdf_edition, verify_chapter_indexed
from app.ingestion.pdf_extractor import compute_file_hash, extract_pdf_pages
from app.ingestion.question_extractor import extract_textbook_questions
from app.ingestion.structure_parser import parse_chapter_structure
from app.rag.chunker import chunk_blocks
from app.rag.vector_store import (
    reset_strategy_collection,
    upsert_knowledge_chunks,
    upsert_textbook_questions,
)


def run_ingestion(
    db: Session,
    force: bool = False,
    strategies: List[Dict[str, Any]] | None = None,
    trigger_source: str = "manual",
) -> Dict[str, Any]:
    """Ingest all available NCERT Class 10 Maths PDFs idempotently and update source/history tables."""
    settings = get_settings()
    pdf_dir = Path(settings.textbook_dir)
    chunks_out_dir = Path(settings.chunks_dir)
    questions_out_dir = Path(settings.questions_dir)
    chunks_out_dir.mkdir(parents=True, exist_ok=True)
    questions_out_dir.mkdir(parents=True, exist_ok=True)

    if strategies is None:
        strategies = [
            {"strategy": "A", "chunk_size": settings.chunk_size_tokens, "overlap": settings.chunk_overlap_tokens},
            {"strategy": "B", "chunk_size": 500, "overlap": 100},
        ]

    if force:
        for st in strategies:
            reset_strategy_collection(st["strategy"])

    started_at = datetime.now(timezone.utc)
    docs_ingested = 0
    docs_skipped = 0
    total_chunks_added = 0
    total_questions_added = 0
    ingested_chapters: List[str] = []

    for ch in NCERT_CHAPTERS:
        pdf_path = pdf_dir / f"{ch['code']}.pdf"
        source_url = f"{NCERT_PDF_BASE}/{ch['code']}.pdf"
        src = db.query(NcertSourceModel).filter(NcertSourceModel.code == ch["code"]).first()

        if not pdf_path.exists():
            if not src:
                db.add(
                    NcertSourceModel(
                        code=ch["code"],
                        chapter_number=ch["number"],
                        chapter=ch["name"],
                        source_url=source_url,
                        downloaded=False,
                        indexed=False,
                        error_message="PDF not downloaded yet",
                    )
                )
                db.commit()
            continue

        file_hash = compute_file_hash(pdf_path)
        edition = detect_pdf_edition(pdf_path)
        doc_id = f"doc_{ch['code']}"
        existing = db.query(DocumentModel).filter(DocumentModel.document_id == doc_id).first()

        if existing and existing.file_hash == file_hash and not force:
            docs_skipped += 1
            ingested_chapters.append(ch["name"])
            ver = verify_chapter_indexed(db, ch["name"], strategy="A")
            if not src:
                src = NcertSourceModel(code=ch["code"], chapter_number=ch["number"], chapter=ch["name"], source_url=source_url)
                db.add(src)
            src.edition = edition
            src.downloaded = True
            src.file_hash = file_hash
            src.extracted = True
            src.chunked = ver["chunk_count"] > 0
            src.embedded = ver["embedded_count"] > 0
            src.indexed = ver["verified"]
            src.chunk_count = ver["chunk_count"]
            src.question_count = ver["question_count"]
            src.error_message = ""
            db.commit()
            continue

        if existing:
            db.query(ChunkModel).filter(ChunkModel.document_id == doc_id).delete()
            db.query(TextbookQuestionModel).filter(TextbookQuestionModel.document_id == doc_id).delete()
            db.delete(existing)
            db.flush()

        pages = extract_pdf_pages(pdf_path)
        blocks = parse_chapter_structure(pages, ch["name"])
        tb_questions = extract_textbook_questions(blocks)

        doc_row = DocumentModel(
            document_id=doc_id,
            chapter_number=ch["number"],
            chapter=ch["name"],
            filename=pdf_path.name,
            file_hash=file_hash,
            page_count=len(pages),
        )
        db.add(doc_row)

        for q in tb_questions:
            db.add(
                TextbookQuestionModel(
                    question_id=q.question_id,
                    document_id=doc_id,
                    chapter=q.chapter,
                    section=q.section,
                    source_page=q.source_page,
                    question_number=q.question_number,
                    kind=q.kind,
                    question_text=q.question_text,
                    normalized_text=q.normalized_text,
                )
            )
        upsert_textbook_questions(tb_questions)
        total_questions_added += len(tb_questions)

        (questions_out_dir / f"{ch['code']}_questions.json").write_text(
            json.dumps([q.__dict__ for q in tb_questions], indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        for st in strategies:
            strat_name = st["strategy"]
            chunks = chunk_blocks(
                blocks,
                chunk_size=int(st["chunk_size"]),
                overlap=int(st["overlap"]),
                strategy=strat_name,
            )
            for c in chunks:
                db.add(
                    ChunkModel(
                        chunk_id=c.chunk_id,
                        document_id=doc_id,
                        chapter=c.chapter,
                        section=c.section,
                        page=c.page,
                        kind=c.kind,
                        content=c.content,
                        token_count=c.token_count,
                        strategy=strat_name,
                    )
                )
            upsert_knowledge_chunks(chunks, strategy=strat_name)
            if strat_name == "A":
                total_chunks_added += len(chunks)
            (chunks_out_dir / f"{ch['code']}_strategy_{strat_name}.json").write_text(
                json.dumps([c.__dict__ for c in chunks], indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

        db.commit()
        ver = verify_chapter_indexed(db, ch["name"], strategy="A")
        if not src:
            src = NcertSourceModel(code=ch["code"], chapter_number=ch["number"], chapter=ch["name"], source_url=source_url)
            db.add(src)
        src.edition = edition
        src.downloaded = True
        src.file_hash = file_hash
        src.extracted = len(pages) > 0
        src.chunked = ver["chunk_count"] > 0
        src.embedded = ver["embedded_count"] > 0
        src.indexed = ver["verified"]
        src.chunk_count = ver["chunk_count"]
        src.question_count = ver["question_count"]
        src.last_updated = datetime.now(timezone.utc)
        src.error_message = ""
        db.commit()

        docs_ingested += 1
        ingested_chapters.append(ch["name"])

    total_chunks_db = db.query(ChunkModel).filter(ChunkModel.strategy == "A").count()
    total_q_db = db.query(TextbookQuestionModel).count()

    db.add(
        IngestionHistoryModel(
            history_id=f"ing_{uuid.uuid4().hex[:10]}",
            trigger_source=trigger_source,
            status="success",
            chapters_checked=len(NCERT_CHAPTERS),
            chapters_updated=docs_ingested,
            chapters_skipped=docs_skipped,
            chunks_created=total_chunks_added,
            questions_extracted=total_questions_added,
            details_json=json.dumps({"chapters": ingested_chapters}),
            error_message="",
            started_at=started_at,
            completed_at=datetime.now(timezone.utc),
        )
    )
    db.commit()

    return {
        "documents_ingested": docs_ingested,
        "documents_skipped": docs_skipped,
        "total_chunks": total_chunks_db,
        "total_textbook_questions": total_q_db,
        "chapters": ingested_chapters,
    }
