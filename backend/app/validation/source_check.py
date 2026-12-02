"""Check 6: Source & textbook grounding validation."""

import re
from typing import Any, Dict, List


def check_source_grounding(
    chapter: str,
    section_ref: str,
    source_page: int,
    retrieved_passages: List[Dict[str, Any]],
    question_text: str,
) -> Dict[str, Any]:
    if not retrieved_passages:
        return {
            "status": "failed",
            "reason": "Unable to generate a supported question for this slot from the selected chapters.",
            "matched_chunk_id": "",
        }

    if not chapter or not section_ref or int(source_page) <= 0:
        return {
            "status": "failed",
            "reason": "Missing mandatory source citation (chapter, section, or page number).",
            "matched_chunk_id": "",
        }

    # Verify the cited chapter and page appear in the retrieved passages for this slot
    matched = [
        p
        for p in retrieved_passages
        if p.get("chapter", "").strip().lower() == chapter.strip().lower()
        and int(p.get("page", 0)) == int(source_page)
    ]

    if not matched:
        # Allow matching same chapter & section if page shifted slightly, otherwise fail
        same_chapter = [
            p
            for p in retrieved_passages
            if p.get("chapter", "").strip().lower() == chapter.strip().lower()
        ]
        if not same_chapter:
            return {
                "status": "failed",
                "reason": "Cited source chapter/page was not present in the retrieved NCERT passages.",
                "matched_chunk_id": "",
            }
        # Reject hallucinated page numbers not in retrieved context
        valid_pages = sorted({int(p.get("page", 0)) for p in same_chapter})
        return {
            "status": "failed",
            "reason": f"Cited page {source_page} not found in retrieved NCERT pages {valid_pages}.",
            "matched_chunk_id": "",
        }

    best_chunk = matched[0]
    # Check light keyword overlap between question/section and retrieved passage content
    q_words = {w for w in re.findall(r"[a-z]{4,}", question_text.lower())}
    p_words = {w for w in re.findall(r"[a-z]{4,}", best_chunk.get("content", "").lower())}
    overlap = len(q_words & p_words)
    if overlap == 0 and len(q_words) >= 4:
        return {
            "status": "flagged",
            "reason": "Source page exists in retrieved context, but lexical overlap with passage is low.",
            "matched_chunk_id": best_chunk.get("chunk_id", ""),
        }

    return {
        "status": "passed",
        "reason": f"Verified against NCERT {chapter}, {section_ref}, page {source_page}.",
        "matched_chunk_id": best_chunk.get("chunk_id", ""),
    }
