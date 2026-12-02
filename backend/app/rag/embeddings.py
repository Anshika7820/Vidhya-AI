"""Local embedding provider supporting lightweight ONNX (for 512 MB cloud) and SentenceTransformer."""

from functools import lru_cache
import os
from typing import Any, List
import numpy as np

from app.config import get_settings


def _use_onnx_backend() -> bool:
    settings = get_settings()
    backend = settings.embedding_backend.strip().lower()
    if backend == "onnx":
        return True
    if backend == "sentence_transformers":
        return False
    # Auto: use low-memory ONNX runtime on Render / cloud containers
    return os.environ.get("RENDER", "").lower() == "true"


@lru_cache(maxsize=1)
def get_embedding_model() -> Any:
    if _use_onnx_backend():
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        return ("onnx", ONNXMiniLM_L6_V2())

    import torch
    from sentence_transformers import SentenceTransformer

    try:
        torch.set_num_threads(1)
    except Exception:
        pass

    settings = get_settings()
    try:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        return ("st", SentenceTransformer(settings.embedding_model, local_files_only=True))
    except Exception:
        os.environ.pop("HF_HUB_OFFLINE", None)
        return ("st", SentenceTransformer(settings.embedding_model))


def embed_texts(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []
    kind, model = get_embedding_model()
    if kind == "onnx":
        vecs = model(texts)
        arr = np.asarray(vecs, dtype=float)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        arr = arr / norms
        return [v.tolist() for v in arr]

    vecs = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in np.asarray(vecs, dtype=float)]


def embed_query(query: str) -> List[float]:
    return embed_texts([query])[0]
