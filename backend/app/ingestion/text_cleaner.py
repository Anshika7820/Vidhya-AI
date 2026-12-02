"""Clean extracted NCERT text while preserving mathematical expressions and symbols."""

import re
from typing import List

HEADER_FOOTER_PATTERNS = [
    re.compile(r"^\s*MATHEMATICS\s*$", re.IGNORECASE),
    re.compile(r"^\s*Rationalised\s+20\d{2}-\d{2}\s*$", re.IGNORECASE),
    re.compile(r"^\s*Reprint\s+20\d{2}-\d{2}\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d{1,3}\s*$"),
    re.compile(r"^\s*CHAPTER\s+\d+\s*$", re.IGNORECASE),
]

UNICODE_REPLACEMENTS = {
    "\u2212": "-",
    "\u2013": "-",
    "\u2014": "-",
    "\u00d7": "×",
    "\u00f7": "÷",
    "\uf020": " ",
    "\uf028": "(",
    "\uf029": ")",
    "\uf02b": "+",
    "\uf02d": "-",
    "\uf03d": "=",
    "\uf040": "≅",
    "\uf044": "Δ",
    "\uf05b": "[",
    "\uf05d": "]",
    "\uf070": "π",
    "\uf071": "θ",
    "\uf0a3": "≤",
    "\uf0b1": "±",
    "\uf0b3": "≥",
    "\uf0b4": "×",
    "\uf0b8": "÷",
    "\uf0b9": "≠",
    "\uf0be": "/",
    "\uf0d0": "∠",
    "\uf0d6": "√",
    "\uf0d7": "·",
    "\u00a0": " ",
}


def normalize_math_symbols(text: str) -> str:
    for src, dst in UNICODE_REPLACEMENTS.items():
        text = text.replace(src, dst)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def clean_page_lines(lines: List[str], chapter_name: str) -> str:
    chapter_upper = chapter_name.strip().upper()
    cleaned: List[str] = []
    for idx, line in enumerate(lines):
        normalized = normalize_math_symbols(line)
        if not normalized:
            continue
        is_edge = idx < 3 or idx >= len(lines) - 3
        if is_edge and normalized.upper() == chapter_upper:
            continue
        if is_edge and any(pat.match(normalized) for pat in HEADER_FOOTER_PATTERNS):
            continue
        if re.match(r"^\s*Rationalised\s+20\d{2}-\d{2}\s*$", normalized, re.IGNORECASE):
            continue
        cleaned.append(normalized)

    text = "\n".join(cleaned)
    text = re.sub(r"([a-zA-Z])-\n([a-zA-Z])", r"\1\2", text)
    return text
