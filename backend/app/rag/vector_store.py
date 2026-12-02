"""ChromaDB vector store managing separate Knowledge Chunks and Textbook Questions collections."""

from functools import lru_cache
from pathlib import Path
from typing import Any, List

from app.config import get_settings
from app.ingestion.question_extractor import ExtractedQuestion
from app.rag.chunker import TextChunk
from app.rag.embeddings import embed_texts

KNOWLEDGE_COLLECTION_PREFIX = "ncert_knowledge"
QUESTIONS_COLLECTION_NAME = "ncert_textbook_questions"


@lru_cache(maxsize=1)
def get_chroma_client() -> Any:
    import chromadb

    settings = get_settings()
    persist_dir = Path(settings.chroma_persist_dir)
    persist_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(persist_dir))


def get_knowledge_collection(strategy: str = "A"):
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=f"{KNOWLEDGE_COLLECTION_PREFIX}_{strategy}",
        metadata={"hnsw:space": "cosine"},
    )


def get_textbook_questions_collection():
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=QUESTIONS_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def upsert_knowledge_chunks(chunks: List[TextChunk], strategy: str = "A") -> int:
    if not chunks:
        return 0
    collection = get_knowledge_collection(strategy)
    batch_size = 64
    total = 0
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        embeddings = embed_texts([c.content for c in batch])
        collection.upsert(
            ids=[c.chunk_id for c in batch],
            embeddings=embeddings,
            documents=[c.content for c in batch],
            metadatas=[
                {
                    "chapter": c.chapter,
                    "section": c.section,
                    "page": int(c.page),
                    "kind": c.kind,
                    "token_count": int(c.token_count),
                    "strategy": c.strategy,
                }
                for c in batch
            ],
        )
        total += len(batch)
    return total


def upsert_textbook_questions(questions: List[ExtractedQuestion]) -> int:
    if not questions:
        return 0
    collection = get_textbook_questions_collection()
    batch_size = 64
    total = 0
    for i in range(0, len(questions), batch_size):
        batch = questions[i : i + batch_size]
        embeddings = embed_texts([q.normalized_text for q in batch])
        collection.upsert(
            ids=[q.question_id for q in batch],
            embeddings=embeddings,
            documents=[q.question_text for q in batch],
            metadatas=[
                {
                    "chapter": q.chapter,
                    "section": q.section,
                    "source_page": int(q.source_page),
                    "question_number": q.question_number,
                    "kind": q.kind,
                }
                for q in batch
            ],
        )
        total += len(batch)
    return total


def reset_strategy_collection(strategy: str) -> None:
    client = get_chroma_client()
    name = f"{KNOWLEDGE_COLLECTION_PREFIX}_{strategy}"
    try:
        client.delete_collection(name)
    except Exception:
        pass
