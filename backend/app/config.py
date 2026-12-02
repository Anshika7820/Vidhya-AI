from functools import lru_cache
from pathlib import Path
from typing import Any
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
REPO_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server-only LLM config — NEVER serialize or expose to API responses or logs
    llm_provider: str = "gemini"
    llm_model: str = "gemini-2.5-flash"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    groq_api_key: str = ""
    anthropic_api_key: str = ""
    ai_mock_mode: bool = False
    ai_timeout_seconds: int = 45

    # Background auto-fetch schedule (default weekly = 168 hours)
    auto_fetch_enabled: bool = False
    auto_fetch_interval_hours: int = 168

    # Optional admin token (when set, admin routes require X-Admin-Token header)
    admin_api_token: str = ""

    # RAG & Vector DB config
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_backend: str = "auto"  # auto | sentence_transformers | onnx
    chunk_size_tokens: int = 300
    chunk_overlap_tokens: int = 50
    chroma_persist_dir: str = str(BASE_DIR / "data" / "vector_store")

    # Validation thresholds
    copy_text_threshold: float = 0.72
    copy_embedding_threshold: float = 0.82
    copy_structure_threshold: float = 0.80
    duplicate_concept_threshold: float = 0.78

    # Storage paths
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'vidhya_papers.db').as_posix()}"
    textbook_dir: str = str(BASE_DIR / "data" / "textbook")
    chunks_dir: str = str(BASE_DIR / "data" / "chunks")
    questions_dir: str = str(BASE_DIR / "data" / "textbook_questions")
    templates_dir: str = str(REPO_ROOT / "templates")
    generated_dir: str = str(REPO_ROOT / "generated")

    @field_validator("ai_mock_mode", "auto_fetch_enabled", mode="before")
    @classmethod
    def _parse_lenient_bool(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        s = str(v or "").strip().lower()
        if s.startswith("true") or s.startswith("1") or s.startswith("yes"):
            return True
        if s.startswith("false") or s.startswith("0") or s.startswith("no") or not s:
            return False
        raise ValueError(f"Invalid boolean setting: {v!r}")


NCERT_CHAPTERS = [
    {"number": 1, "code": "jemh101", "name": "Real Numbers"},
    {"number": 2, "code": "jemh102", "name": "Polynomials"},
    {"number": 3, "code": "jemh103", "name": "Pair of Linear Equations in Two Variables"},
    {"number": 4, "code": "jemh104", "name": "Quadratic Equations"},
    {"number": 5, "code": "jemh105", "name": "Arithmetic Progressions"},
    {"number": 6, "code": "jemh106", "name": "Triangles"},
    {"number": 7, "code": "jemh107", "name": "Coordinate Geometry"},
    {"number": 8, "code": "jemh108", "name": "Introduction to Trigonometry"},
    {"number": 9, "code": "jemh109", "name": "Some Applications of Trigonometry"},
    {"number": 10, "code": "jemh110", "name": "Circles"},
    {"number": 11, "code": "jemh111", "name": "Areas Related to Circles"},
    {"number": 12, "code": "jemh112", "name": "Surface Areas and Volumes"},
    {"number": 13, "code": "jemh113", "name": "Statistics"},
    {"number": 14, "code": "jemh114", "name": "Probability"},
]


@lru_cache
def get_settings() -> Settings:
    return Settings()
