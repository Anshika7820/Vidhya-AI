"""Local sentence-transformer embedding provider with lazy import and offline-first cache loading."""

from functools import lru_cache
import os
from typing import Any, List
import numpy as np

from app.config import get_settings


@lru_cache(maxsize=1)
def get_embedding_model() -> Any:
    import torch
    from sentence_transformers import SentenceTransformer

    try:
        torch.set_num_threads(1)
    except Exception:
        pass

    settings = get_settings()
    try:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        return SentenceTransformer(settings.embedding_model, local_files_only=True)
    except Exception:
        os.environ.pop("HF_HUB_OFFLINE", None)
        return SentenceTransformer(settings.embedding_model)


def embed_texts(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []
    model = get_embedding_model()
    vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in np.asarray(vecs, dtype=float)]


def embed_query(query: str) -> List[float]:
    return embed_texts([query])[0]
