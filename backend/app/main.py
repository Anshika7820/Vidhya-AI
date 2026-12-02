"""FastAPI application entry point with safe error handling, template seeding, and weekly NCERT scheduler."""

import asyncio
from contextlib import asynccontextmanager, suppress
import threading
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.ingestion.ncert_auto_fetch import run_auto_fetch_and_ingest
from app.rag.embeddings import get_embedding_model
from app.rag.vector_store import get_chroma_client
from app.routes import admin, export, generation, ingestion, questions, templates
from app.security import generic_error_message
from app.services.template_service import seed_templates_from_disk


def _warmup_rag_models():
    try:
        get_chroma_client()
        get_embedding_model()
        if get_settings().auto_fetch_enabled:
            from app.db import DocumentModel

            db = SessionLocal()
            try:
                if db.query(DocumentModel).count() < 14:
                    run_auto_fetch_and_ingest(db, force_download=False, trigger_source="startup_auto_fetch")
            finally:
                db.close()
    except Exception:
        pass


async def _weekly_ncert_refresh_loop():
    settings = get_settings()
    interval_seconds = max(3600, int(settings.auto_fetch_interval_hours) * 3600)
    while True:
        await asyncio.sleep(interval_seconds)
        db = SessionLocal()
        try:
            run_auto_fetch_and_ingest(db, force_download=False, trigger_source="scheduled_weekly")
        except Exception:
            pass
        finally:
            db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_templates_from_disk(db)
    finally:
        db.close()

    bg_task = None
    if get_settings().auto_fetch_enabled:
        bg_task = asyncio.create_task(_weekly_ncert_refresh_loop())
    threading.Thread(target=_warmup_rag_models, daemon=True).start()
    yield
    if bg_task:
        bg_task.cancel()
        with suppress(asyncio.CancelledError):
            await bg_task


app = FastAPI(
    title="Vidhya NCERT Class 10 Maths Question Paper Generator",
    version="1.1.0",
    lifespan=lifespan,
    docs_url="/api/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_global_exception_handler(_request: Request, _exc: Exception):
    return JSONResponse(status_code=500, content={"detail": generic_error_message()})


@app.get("/")
def root():
    return {
        "status": "ok",
        "service": "Vidhya NCERT Class 10 Mathematics Question Paper Generator API",
        "health": "/api/health",
        "docs": "/api/docs",
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.include_router(ingestion.router)
app.include_router(templates.router)
app.include_router(generation.router)
app.include_router(questions.router)
app.include_router(export.router)
app.include_router(admin.router)
