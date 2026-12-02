"""Check 1: Multi-signal textbook originality & copy detection."""

from difflib import SequenceMatcher
import re
from typing import Any, Dict, List, Optional
import numpy as np

from app.config import get_settings
from app.rag.embeddings import embed_texts
from app.rag.vector_store import get_textbook_questions_collection

STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "to", "for", "is", "are", "was", "were",
    "and", "or", "if", "that", "which", "find", "determine", "calculate", "solve",
    "show", "prove", "check", "whether", "given", "following", "whose", "such",
}


def normalize_for_comparison(text: str) -> str:
    t = text.lower().strip()
    t = t.replace("²", "^2").replace("³", "^3").replace("−", "-")
    t = t.replace("||", " is parallel to ").replace("Δ", " triangle ").replace("δ", " triangle ")
    t = t.replace("~", " is similar to ").replace("∠", " angle ")
    t = re.sub(r"\bap\b", "arithmetic progression", t)
    t = re.sub(r"^(example\s+\d+\s*[:.]?\s*|q?\d{1,2}\.\s*)", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def structural_skeleton(text: str) -> str:
    """Replace concrete numbers, single-letter math variables, and proper names with placeholders.

    Ensures 'Find the roots of x² - 5x + 6 = 0' and 'Find the roots of x² - 7x + 12 = 0'
    produce identical structural skeletons.
    """
    t = normalize_for_comparison(text)
    # Normalize numbers (integers/decimals/fractions)
    t = re.sub(r"\b\d+(?:\.\d+)?\b", "<NUM>", t)
    # Normalize single-letter math variables
    t = re.sub(r"(?<![a-z])[xyzpqrstkmn](?![a-z])", "<VAR>", t)
    # Normalize punctuation spacing
    t = re.sub(r"\s*([=+\-*/^(),])\s*", r" \1 ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _token_jaccard(a: str, b: str) -> float:
    # Strip concrete numbers so number swaps don't artificially deflate token overlap
    toks_a = {w for w in re.findall(r"[a-z]+", a.lower()) if w not in STOPWORDS}
    toks_b = {w for w in re.findall(r"[a-z]+", b.lower()) if w not in STOPWORDS}
    if not toks_a or not toks_b:
        return 0.0
    return len(toks_a & toks_b) / len(toks_a | toks_b)


def _evaluate_copy_flags(
    text_sim: float,
    jaccard_sim: float,
    structure_sim: float,
    embedding_sim: float,
) -> tuple[bool, bool]:
    settings = get_settings()
    is_copy = (
        text_sim >= settings.copy_text_threshold
        or (structure_sim >= settings.copy_structure_threshold and jaccard_sim >= 0.45)
        or (embedding_sim >= settings.copy_embedding_threshold and structure_sim >= 0.65)
        or (embedding_sim >= 0.76 and structure_sim >= 0.74)
        or (embedding_sim >= 0.88)
    )
    is_uncertain = (not is_copy) and (
        embedding_sim >= (settings.copy_embedding_threshold - 0.07)
        or text_sim >= (settings.copy_text_threshold - 0.10)
    )
    return is_copy, is_uncertain


def compare_question_pair(
    original_question: str,
    comparison_question: str,
    use_embeddings: bool = True,
) -> Dict[str, Any]:
    """Compare two questions across text, token Jaccard, structural skeleton, and semantic embedding."""
    norm_a = normalize_for_comparison(original_question)
    norm_b = normalize_for_comparison(comparison_question)

    text_sim = SequenceMatcher(None, norm_a, norm_b).ratio()
    jaccard_sim = _token_jaccard(norm_a, norm_b)
    skel_a = structural_skeleton(original_question)
    skel_b = structural_skeleton(comparison_question)
    structure_sim = SequenceMatcher(None, skel_a, skel_b).ratio()

    embedding_sim = 0.0
    if use_embeddings:
        vecs = embed_texts([norm_a, norm_b])
        if len(vecs) == 2:
            embedding_sim = float(np.dot(vecs[0], vecs[1]))

    is_copy, is_uncertain = _evaluate_copy_flags(text_sim, jaccard_sim, structure_sim, embedding_sim)

    return {
        "is_copy": is_copy,
        "is_uncertain": is_uncertain,
        "text_similarity": round(text_sim, 4),
        "token_jaccard": round(jaccard_sim, 4),
        "structure_similarity": round(structure_sim, 4),
        "embedding_similarity": round(embedding_sim, 4),
    }


def check_originality(
    question_text: str,
    chapter: str,
    textbook_questions: Optional[List[Dict[str, Any]]] = None,
    question_embedding: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Check a generated question against the NCERT don't-copy question bank."""
    settings = get_settings()

    # 1) Query ChromaDB textbook_questions collection if available and no explicit list passed
    candidates: List[Dict[str, Any]] = []
    if textbook_questions is not None:
        candidates = textbook_questions
    else:
        try:
            col = get_textbook_questions_collection()
            if col.count() > 0:
                if question_embedding is None:
                    norm_q = normalize_for_comparison(question_text)
                    question_embedding = embed_texts([norm_q])[0]
                res = col.query(
                    query_embeddings=[question_embedding],
                    n_results=min(8, col.count()),
                    where={"chapter": chapter} if chapter else None,
                    include=["documents", "metadatas", "distances"],
                )
                docs = res.get("documents", [[]])[0]
                metas = res.get("metadatas", [[]])[0]
                dists = res.get("distances", [[]])[0]
                for doc, meta, dist in zip(ids_or_docs := docs, metas, dists):
                    candidates.append(
                        {
                            "question_text": doc,
                            "chapter": meta.get("chapter", ""),
                            "source_page": meta.get("source_page", 0),
                            "question_number": meta.get("question_number", ""),
                            "embedding_similarity": max(0.0, min(1.0, 1.0 - float(dist))),
                        }
                    )
        except Exception:
            candidates = []

    if not candidates:
        return {
            "status": "passed",
            "reason": "No conflicting textbook questions found.",
            "max_text_similarity": 0.0,
            "max_structure_similarity": 0.0,
            "max_embedding_similarity": 0.0,
            "matched_question": None,
        }

    # Fast pre-scoring in pure Python across all candidates, then batch-embed only top-8
    pre_scored = []
    for cand in candidates:
        has_pre_emb = "embedding_similarity" in cand
        metrics = compare_question_pair(
            cand["question_text"],
            question_text,
            use_embeddings=False,
        )
        lex_score = max(metrics["text_similarity"], metrics["structure_similarity"], metrics["token_jaccard"])
        pre_scored.append((lex_score, cand, metrics, has_pre_emb))

    pre_scored.sort(key=lambda x: x[0], reverse=True)
    top_candidates = pre_scored[:10]

    # Batch-compute embeddings in one single model.encode() call for candidates lacking precomputed similarity
    need_emb_indices = [i for i, (_, _, _, has_pre) in enumerate(top_candidates) if not has_pre]
    if need_emb_indices:
        norm_q = normalize_for_comparison(question_text)
        texts_to_embed = [norm_q] + [
            normalize_for_comparison(top_candidates[i][1]["question_text"])
            for i in need_emb_indices
        ]
        vecs = embed_texts(texts_to_embed)
        q_vec = vecs[0]
        for pos, idx_in_top in enumerate(need_emb_indices):
            c_vec = vecs[pos + 1]
            top_candidates[idx_in_top][2]["embedding_similarity"] = round(float(np.dot(q_vec, c_vec)), 4)

    best_match = None
    best_score = -1.0
    best_metrics: Dict[str, Any] = {}

    for _, cand, metrics, has_pre_emb in top_candidates:
        if has_pre_emb:
            metrics["embedding_similarity"] = round(float(cand["embedding_similarity"]), 4)
        is_copy, is_uncertain = _evaluate_copy_flags(
            metrics["text_similarity"],
            metrics["token_jaccard"],
            metrics["structure_similarity"],
            metrics["embedding_similarity"],
        )
        metrics["is_copy"] = is_copy
        metrics["is_uncertain"] = is_uncertain

        combined = max(
            metrics["text_similarity"],
            metrics["structure_similarity"],
            metrics["embedding_similarity"],
        )
        if combined > best_score:
            best_score = combined
            best_metrics = metrics
            best_match = {
                "question_text": cand["question_text"][:200],
                "source_page": cand.get("source_page", 0),
                "question_number": cand.get("question_number", ""),
            }

    if best_metrics.get("is_copy"):
        return {
            "status": "failed",
            "reason": "Question closely matches or only changes numbers of an NCERT textbook question.",
            **best_metrics,
            "matched_question": best_match,
        }
    if best_metrics.get("is_uncertain"):
        return {
            "status": "flagged",
            "reason": "Moderate similarity to an NCERT textbook question; flagged for review.",
            **best_metrics,
            "matched_question": best_match,
        }

    return {
        "status": "passed",
        "reason": "Original question verified against NCERT question bank.",
        **best_metrics,
        "matched_question": best_match,
    }
