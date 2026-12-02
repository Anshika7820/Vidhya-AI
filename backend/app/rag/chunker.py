"""Token-aware textbook chunker preserving section, page, and kind metadata."""

from dataclasses import dataclass
import hashlib
import re
from typing import List

from app.ingestion.structure_parser import StructuredBlock

# Regex tokenizer that splits words, numbers, math symbols, and punctuation into BPE-like units offline
_TOKEN_RE = re.compile(r"[A-Za-z]+|\d+(?:\.\d+)?|[^\w\s]|\s+")


@dataclass
class TextChunk:
    chunk_id: str
    chapter: str
    section: str
    page: int
    kind: str
    content: str
    token_count: int
    strategy: str


def _tokenize(text: str) -> List[str]:
    return [tok for tok in _TOKEN_RE.findall(text) if tok.strip()]


def count_tokens(text: str) -> int:
    return len(_tokenize(text))


def _stable_chunk_id(chapter: str, section: str, page: int, kind: str, strategy: str, idx: int, content: str) -> str:
    raw = f"{strategy}|{chapter}|{section}|{page}|{kind}|{idx}|{content[:80]}"
    return f"chk_{strategy}_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def chunk_blocks(
    blocks: List[StructuredBlock],
    chunk_size: int = 300,
    overlap: int = 50,
    strategy: str = "A",
) -> List[TextChunk]:
    """Split structured NCERT blocks into token-bounded overlapping chunks."""
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    chunks: List[TextChunk] = []
    step = max(1, chunk_size - overlap)

    for b_idx, block in enumerate(blocks):
        raw_tokens = _TOKEN_RE.findall(block.content)
        word_positions = [i for i, t in enumerate(raw_tokens) if t.strip()]
        if not word_positions:
            continue

        if len(word_positions) <= chunk_size:
            cid = _stable_chunk_id(
                block.chapter, block.section, block.page, block.kind, strategy, b_idx, block.content
            )
            chunks.append(
                TextChunk(
                    chunk_id=cid,
                    chapter=block.chapter,
                    section=block.section,
                    page=block.page,
                    kind=block.kind,
                    content=block.content,
                    token_count=len(word_positions),
                    strategy=strategy,
                )
            )
            continue

        start = 0
        sub_idx = 0
        while start < len(word_positions):
            end = min(len(word_positions), start + chunk_size)
            raw_start = word_positions[start]
            raw_end = word_positions[end - 1] + 1
            sub_text = "".join(raw_tokens[raw_start:raw_end]).strip()
            if sub_text:
                cid = _stable_chunk_id(
                    block.chapter,
                    block.section,
                    block.page,
                    block.kind,
                    strategy,
                    b_idx * 100 + sub_idx,
                    sub_text,
                )
                chunks.append(
                    TextChunk(
                        chunk_id=cid,
                        chapter=block.chapter,
                        section=block.section,
                        page=block.page,
                        kind=block.kind,
                        content=sub_text,
                        token_count=end - start,
                        strategy=strategy,
                    )
                )
            if end >= len(word_positions):
                break
            start += step
            sub_idx += 1

    return chunks
