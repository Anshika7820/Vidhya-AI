"""Chapter-filtered RAG retriever over NCERT knowledge chunks."""

from typing import Any, Dict, List, Optional

from app.rag.embeddings import embed_query
from app.rag.vector_store import get_knowledge_collection


def retrieve_passages(
    query: str,
    selected_chapters: List[str],
    top_k: int = 5,
    strategy: str = "A",
    preferred_kinds: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    if not selected_chapters:
        return []

    collection = get_knowledge_collection(strategy)
    if collection.count() == 0:
        return []

    q_emb = embed_query(query)
    where_filter: Dict[str, Any]
    if len(selected_chapters) == 1:
        where_filter = {"chapter": selected_chapters[0]}
    else:
        where_filter = {"chapter": {"$in": selected_chapters}}

    n_results = min(max(top_k * 2, top_k), collection.count())
    res = collection.query(
        query_embeddings=[q_emb],
        n_results=n_results,
        where=where_filter,
        include=["documents", "metadatas", "distances"],
    )

    docs = res.get("documents", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    dists = res.get("distances", [[]])[0]
    ids = res.get("ids", [[]])[0]

    results: List[Dict[str, Any]] = []
    for cid, doc, meta, dist in zip(ids, docs, metas, dists):
        chapter = meta.get("chapter", "")
        if chapter not in selected_chapters:
            continue
        score = max(0.0, min(1.0, 1.0 - float(dist)))
        kind = meta.get("kind", "explanation")
        # Slight rank bonus if caller prefers conceptual explanation/worked examples over raw exercise lists
        rank_score = score + (0.04 if preferred_kinds and kind in preferred_kinds else 0.0)
        results.append(
            {
                "chunk_id": cid,
                "chapter": chapter,
                "section": meta.get("section", ""),
                "page": int(meta.get("page", 0)),
                "kind": kind,
                "score": round(score, 4),
                "_rank_score": rank_score,
                "content": doc,
            }
        )

    results.sort(key=lambda item: item["_rank_score"], reverse=True)
    for item in results:
        item.pop("_rank_score", None)
    return results[:top_k]
