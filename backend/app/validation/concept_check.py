"""Check 2: One fact, one question (duplicate concept detection)."""

import re
from typing import Any, Dict, List, Optional
import numpy as np

from app.config import get_settings
from app.rag.embeddings import embed_texts


def normalize_concept_id(concept_id: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", concept_id.upper()).strip("_")


def check_duplicate_concept(
    concept_id: str,
    question_text: str,
    existing_questions: List[Dict[str, Any]],
    question_embedding: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Ensure the candidate question does not duplicate any accepted question's concept."""
    settings = get_settings()
    norm_cid = normalize_concept_id(concept_id) if concept_id else ""

    if not existing_questions:
        return {"status": "passed", "reason": "First question in paper.", "duplicate_of": None}

    # 1. Exact or normalized concept_id match
    for q in existing_questions:
        other_cid = normalize_concept_id(q.get("concept_id", ""))
        if norm_cid and other_cid and norm_cid == other_cid:
            return {
                "status": "failed",
                "reason": f"Duplicate concept_id '{norm_cid}' already tested in slot {q.get('slot_id')}.",
                "duplicate_of": q.get("slot_id"),
            }

    # 2. Semantic similarity fallback across already accepted questions using cached embeddings
    if question_text:
        missing_idx = [
            i for i, q in enumerate(existing_questions)
            if q.get("question_text") and q.get("embedding") is None
        ]
        texts_to_encode: List[str] = []
        need_q_emb = question_embedding is None
        if need_q_emb:
            texts_to_encode.append(question_text)
        for i in missing_idx:
            texts_to_encode.append(existing_questions[i]["question_text"])

        if texts_to_encode:
            encoded = embed_texts(texts_to_encode)
            pos = 0
            if need_q_emb:
                question_embedding = encoded[0]
                pos = 1
            for idx in missing_idx:
                existing_questions[idx]["embedding"] = encoded[pos]
                pos += 1

        max_sim = 0.0
        max_slot = None
        for q in existing_questions:
            o_vec = q.get("embedding")
            if o_vec is None or question_embedding is None:
                continue
            sim = float(np.dot(question_embedding, o_vec))
            if sim > max_sim:
                max_sim = sim
                max_slot = q.get("slot_id")

        if max_sim >= settings.duplicate_concept_threshold:
            return {
                "status": "failed",
                "reason": f"High semantic overlap ({max_sim:.2f}) with slot {max_slot}; likely tests the same fact.",
                "duplicate_of": max_slot,
                "max_similarity": round(max_sim, 4),
            }

    return {"status": "passed", "reason": "Unique concept verified.", "duplicate_of": None}
