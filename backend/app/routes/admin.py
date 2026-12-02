"""Admin AI & RAG Monitoring API routes."""

from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.ingestion.ncert_auto_fetch import run_auto_fetch_and_ingest
from app.services.admin_service import (
    get_ingestion_history,
    get_ncert_sources_table,
    get_rag_traces,
    get_system_overview,
    get_vector_db_diagnostics,
    list_test_reports,
    run_pytest_and_record,
    run_rag_scenarios,
    run_retrieval_evaluation,
    run_security_self_tests,
    run_validation_benchmark,
)
from app.services.ai_health_service import get_ai_health_summary, run_connectivity_check


def verify_admin_access(x_admin_token: Optional[str] = Header(default=None)):
    settings = get_settings()
    if settings.admin_api_token and x_admin_token != settings.admin_api_token:
        raise HTTPException(status_code=401, detail="Unauthorized admin access.")


router = APIRouter(
    prefix="/api/admin",
    tags=["admin-monitoring"],
    dependencies=[Depends(verify_admin_access)],
)


@router.get("/overview")
def admin_overview(db: Session = Depends(get_db)):
    return get_system_overview(db)


@router.get("/ncert-sources")
def admin_ncert_sources(db: Session = Depends(get_db)):
    return get_ncert_sources_table(db)


@router.post("/ncert/fetch")
def admin_ncert_fetch(
    force: bool = False,
    chapter_code: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return run_auto_fetch_and_ingest(
        db=db,
        force_download=force,
        trigger_source="auto_fetch",
        target_chapter_code=chapter_code,
    )


@router.post("/ncert/rebuild/{chapter_code}")
def admin_rebuild_chapter(chapter_code: str, db: Session = Depends(get_db)):
    return run_auto_fetch_and_ingest(
        db=db,
        force_download=True,
        trigger_source="manual_rebuild",
        target_chapter_code=chapter_code,
    )


@router.get("/ingestion-history")
def admin_ingestion_history(db: Session = Depends(get_db)):
    return get_ingestion_history(db)


@router.get("/vector-db")
def admin_vector_db(db: Session = Depends(get_db)):
    return get_vector_db_diagnostics(db)


@router.get("/ai-health")
def admin_ai_health(db: Session = Depends(get_db)):
    return get_ai_health_summary(db)


@router.post("/ai-health/check")
def admin_ai_health_check(db: Session = Depends(get_db)):
    return run_connectivity_check(db)


@router.get("/traces")
def admin_rag_traces(limit: int = 100, db: Session = Depends(get_db)):
    return get_rag_traces(db, limit=limit)


@router.post("/eval/retrieval")
def admin_eval_retrieval():
    return run_retrieval_evaluation()


@router.post("/eval/scenarios")
def admin_eval_scenarios(db: Session = Depends(get_db)):
    return run_rag_scenarios(db)


@router.post("/eval/validation")
def admin_eval_validation():
    return run_validation_benchmark()


@router.post("/eval/security")
def admin_eval_security():
    return run_security_self_tests()


@router.post("/tests/run")
def admin_run_tests(db: Session = Depends(get_db)):
    return run_pytest_and_record(db)


@router.get("/tests/reports")
def admin_test_reports(db: Session = Depends(get_db)):
    return list_test_reports(db)
