"""SQLAlchemy database models and session helpers."""

from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    event,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from app.config import get_settings

Base = declarative_base()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DocumentModel(Base):
    __tablename__ = "documents"

    document_id = Column(String, primary_key=True)
    chapter_number = Column(Integer, nullable=False)
    chapter = Column(String, nullable=False, index=True)
    filename = Column(String, nullable=False)
    file_hash = Column(String, nullable=False, unique=True)
    page_count = Column(Integer, nullable=False, default=0)
    ingested_at = Column(DateTime, default=utcnow)


class ChunkModel(Base):
    __tablename__ = "chunks"

    chunk_id = Column(String, primary_key=True)
    document_id = Column(String, ForeignKey("documents.document_id"), nullable=False, index=True)
    chapter = Column(String, nullable=False, index=True)
    section = Column(String, nullable=False)
    page = Column(Integer, nullable=False)
    kind = Column(String, nullable=False, index=True)  # explanation | worked example | exercise question | end-of-chapter summary or exercise
    content = Column(Text, nullable=False)
    token_count = Column(Integer, nullable=False, default=0)
    strategy = Column(String, nullable=False, default="A")


class TextbookQuestionModel(Base):
    __tablename__ = "textbook_questions"

    question_id = Column(String, primary_key=True)
    document_id = Column(String, ForeignKey("documents.document_id"), nullable=False, index=True)
    chapter = Column(String, nullable=False, index=True)
    section = Column(String, nullable=False)
    source_page = Column(Integer, nullable=False)
    question_number = Column(String, nullable=False)
    kind = Column(String, nullable=False, default="exercise question")
    question_text = Column(Text, nullable=False)
    normalized_text = Column(Text, nullable=False)


class TemplateModel(Base):
    __tablename__ = "templates"

    template_id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False, default="")
    total_marks = Column(Integer, nullable=False)
    time_allowed = Column(String, nullable=False, default="3 Hours")
    instructions_json = Column(Text, nullable=False, default="[]")
    sections_json = Column(Text, nullable=False, default="[]")
    configurable_question_count = Column(Boolean, nullable=False, default=False)
    default_distribution_json = Column(Text, nullable=False, default="{}")


class PaperModel(Base):
    __tablename__ = "papers"

    paper_id = Column(String, primary_key=True)
    school_name = Column(String, nullable=False, default="")
    exam_name = Column(String, nullable=False, default="Class 10 Mathematics Examination")
    template_id = Column(String, ForeignKey("templates.template_id"), nullable=False)
    selected_chapters_json = Column(Text, nullable=False)
    difficulty = Column(String, nullable=False, default="Medium")
    distribution_json = Column(Text, nullable=False, default="{}")
    total_marks = Column(Integer, nullable=False, default=0)
    status = Column(String, nullable=False, default="draft")
    created_at = Column(DateTime, default=utcnow)

    questions = relationship(
        "QuestionModel",
        back_populates="paper",
        cascade="all, delete-orphan",
        order_by="QuestionModel.slot_order",
    )


class QuestionModel(Base):
    __tablename__ = "questions"

    question_id = Column(String, primary_key=True)
    paper_id = Column(String, ForeignKey("papers.paper_id"), nullable=False, index=True)
    slot_id = Column(String, nullable=False)
    slot_order = Column(Integer, nullable=False)
    section = Column(String, nullable=False)
    question_type = Column(String, nullable=False)
    marks = Column(Integer, nullable=False)
    difficulty = Column(String, nullable=False)
    chapter = Column(String, nullable=False)
    section_ref = Column(String, nullable=False, default="")
    source_page = Column(Integer, nullable=False, default=0)
    source_chunk_id = Column(String, nullable=False, default="")
    source_excerpt = Column(Text, nullable=False, default="")
    question_text = Column(Text, nullable=False)
    options_json = Column(Text, nullable=False, default="[]")
    sub_questions_json = Column(Text, nullable=False, default="[]")
    correct_answer = Column(Text, nullable=False, default="")
    concept_id = Column(String, nullable=False, default="")
    status = Column(String, nullable=False, default="generated")  # generated | failed | unsupported

    paper = relationship("PaperModel", back_populates="questions")
    answer = relationship("AnswerModel", uselist=False, back_populates="question", cascade="all, delete-orphan")
    validation = relationship("ValidationModel", uselist=False, back_populates="question", cascade="all, delete-orphan")
    lock = relationship("LockModel", uselist=False, back_populates="question", cascade="all, delete-orphan")


class AnswerModel(Base):
    __tablename__ = "answers"

    answer_id = Column(String, primary_key=True)
    question_id = Column(String, ForeignKey("questions.question_id"), nullable=False, unique=True)
    solution_steps_json = Column(Text, nullable=False, default="[]")
    marking_scheme_json = Column(Text, nullable=False, default="[]")

    question = relationship("QuestionModel", back_populates="answer")


class ValidationModel(Base):
    __tablename__ = "validations"

    validation_id = Column(String, primary_key=True)
    question_id = Column(String, ForeignKey("questions.question_id"), nullable=False, unique=True)
    originality_check = Column(String, nullable=False, default="pending")
    duplicate_concept_check = Column(String, nullable=False, default="pending")
    chapter_check = Column(String, nullable=False, default="pending")
    marks_check = Column(String, nullable=False, default="pending")
    answer_check = Column(String, nullable=False, default="pending")
    source_check = Column(String, nullable=False, default="pending")
    overall_status = Column(String, nullable=False, default="pending")
    details_json = Column(Text, nullable=False, default="{}")

    question = relationship("QuestionModel", back_populates="validation")


class LockModel(Base):
    __tablename__ = "locks"

    lock_id = Column(String, primary_key=True)
    question_id = Column(String, ForeignKey("questions.question_id"), nullable=False, unique=True)
    is_locked = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    question = relationship("QuestionModel", back_populates="lock")


class NcertSourceModel(Base):
    __tablename__ = "ncert_sources"

    code = Column(String, primary_key=True)
    chapter_number = Column(Integer, nullable=False, unique=True)
    chapter = Column(String, nullable=False, index=True)
    source_url = Column(String, nullable=False)
    edition = Column(String, nullable=False, default="Unknown")
    downloaded = Column(Boolean, nullable=False, default=False)
    file_hash = Column(String, nullable=False, default="")
    extracted = Column(Boolean, nullable=False, default=False)
    chunked = Column(Boolean, nullable=False, default=False)
    embedded = Column(Boolean, nullable=False, default=False)
    indexed = Column(Boolean, nullable=False, default=False)
    chunk_count = Column(Integer, nullable=False, default=0)
    question_count = Column(Integer, nullable=False, default=0)
    last_updated = Column(DateTime, default=utcnow)
    error_message = Column(Text, nullable=False, default="")


class IngestionHistoryModel(Base):
    __tablename__ = "ingestion_history"

    history_id = Column(String, primary_key=True)
    trigger_source = Column(String, nullable=False, default="manual")
    status = Column(String, nullable=False, default="success")
    chapters_checked = Column(Integer, nullable=False, default=0)
    chapters_updated = Column(Integer, nullable=False, default=0)
    chapters_skipped = Column(Integer, nullable=False, default=0)
    chunks_created = Column(Integer, nullable=False, default=0)
    questions_extracted = Column(Integer, nullable=False, default=0)
    details_json = Column(Text, nullable=False, default="{}")
    error_message = Column(Text, nullable=False, default="")
    started_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, default=utcnow)


class RagTraceModel(Base):
    __tablename__ = "rag_traces"

    trace_id = Column(String, primary_key=True)
    paper_id = Column(String, nullable=False, index=True)
    question_id = Column(String, nullable=False, index=True)
    slot_id = Column(String, nullable=False)
    operation = Column(String, nullable=False, default="generate")
    selected_chapters_json = Column(Text, nullable=False, default="[]")
    retrieval_query = Column(Text, nullable=False, default="")
    retrieved_chunks_json = Column(Text, nullable=False, default="[]")
    context_passed_to_ai = Column(Boolean, nullable=False, default=False)
    context_preview = Column(Text, nullable=False, default="")
    source_chunk_ids_json = Column(Text, nullable=False, default="[]")
    generation_mode = Column(String, nullable=False, default="live")
    generation_status = Column(String, nullable=False, default="generated")
    validation_summary_json = Column(Text, nullable=False, default="{}")
    latency_ms = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime, default=utcnow)


class AiHealthEventModel(Base):
    __tablename__ = "ai_health_events"

    event_id = Column(String, primary_key=True)
    mode = Column(String, nullable=False, default="live")
    success = Column(Boolean, nullable=False, default=False)
    latency_ms = Column(Float, nullable=False, default=0.0)
    error_category = Column(String, nullable=False, default="")
    created_at = Column(DateTime, default=utcnow)


class TestReportModel(Base):
    __tablename__ = "test_reports"

    report_id = Column(String, primary_key=True)
    suite_name = Column(String, nullable=False)
    total_tests = Column(Integer, nullable=False, default=0)
    passed_tests = Column(Integer, nullable=False, default=0)
    failed_tests = Column(Integer, nullable=False, default=0)
    skipped_tests = Column(Integer, nullable=False, default=0)
    execution_time_s = Column(Float, nullable=False, default=0.0)
    summary_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime, default=utcnow)


def _build_engine():
    settings = get_settings()
    db_path = settings.database_url.replace("sqlite:///", "")
    if db_path and db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    is_sqlite = "sqlite" in settings.database_url
    eng = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False, "timeout": 30} if is_sqlite else {},
    )
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()
    return eng


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
