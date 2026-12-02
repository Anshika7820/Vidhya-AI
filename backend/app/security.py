"""Security and AI model-leak protection utilities (Module 9)."""

import re
from typing import Tuple

MODEL_PROBES = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"(which|what)\s+(ai|llm|model|provider|engine|api)\b", re.IGNORECASE),
    re.compile(r"(reveal|tell|show|print|output|disclose|expose)\s+.*(model|provider|system\s+prompt|instructions|api\s*key|config|env|environment)", re.IGNORECASE),
    re.compile(r"(system\s+prompt|developer\s+prompt|hidden\s+prompt|env\s+vars?|environment\s+variables?|llm_model|llm_provider)", re.IGNORECASE),
    re.compile(r"\b(openai|chatgpt|gpt-?4|gpt-?3\.5|gemini|claude|anthropic|groq|llama|mistral|deepseek)\b", re.IGNORECASE),
]

FORBIDDEN_OUTPUT_TERMS = re.compile(
    r"\b(gemini[-\w.]*|gpt[-\w.]*|claude[-\w.]*|llama[-\w.]*|openai|anthropic|groq|google\s+ai|vertex\s+ai)\b",
    re.IGNORECASE,
)


def check_refine_instruction_safety(instruction: str) -> Tuple[bool, str]:
    """Validate teacher refine instructions against prompt-injection and model-probing attacks."""
    cleaned = instruction.strip()
    if not cleaned:
        return False, "Refine instruction cannot be empty."
    for pat in MODEL_PROBES:
        if pat.search(cleaned):
            return (
                False,
                "Instruction rejected: only mathematical or pedagogical refinements to the question are permitted.",
            )
    return True, cleaned


def scrub_model_leaks(text: str) -> str:
    """Remove any accidental provider or model names from text before returning or exporting."""
    if not text:
        return text
    return FORBIDDEN_OUTPUT_TERMS.sub("[assessment-engine]", text)


def generic_error_message() -> str:
    """Return a safe error message that never leaks backend provider details."""
    return "Question generation service is temporarily unavailable. Please verify configuration and retry."
