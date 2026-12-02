"""Server-side LLM question generator with multi-provider support, explicit mock mode, and leak scrubbing."""

import hashlib
import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from app.config import get_settings
from app.generation.prompts import SYSTEM_PROMPT, build_generation_prompt, build_refine_prompt
from app.security import generic_error_message, scrub_model_leaks


def _clean_secret(val: str) -> str:
    return (val or "").strip().strip('"').strip("'").strip()


def is_ai_configured() -> bool:
    settings = get_settings()
    provider = _clean_secret(settings.llm_provider).lower()
    key_map = {
        "gemini": settings.gemini_api_key,
        "openai": settings.openai_api_key,
        "groq": settings.groq_api_key,
        "anthropic": settings.anthropic_api_key,
    }
    return bool(_clean_secret(key_map.get(provider) or ""))


def _extract_json_object(raw: str) -> Dict[str, Any]:
    text = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", text, re.DOTALL)
        if brace_match:
            text = brace_match.group(0)
    return json.loads(text)


def _scrub_candidate(data: Dict[str, Any]) -> Dict[str, Any]:
    for key in ("question", "correct_answer", "chapter", "section", "concept_id"):
        if isinstance(data.get(key), str):
            data[key] = scrub_model_leaks(data[key])
    if isinstance(data.get("options"), list):
        data["options"] = [scrub_model_leaks(str(o)) for o in data["options"]]
    if isinstance(data.get("solution_steps"), list):
        data["solution_steps"] = [scrub_model_leaks(str(s)) for s in data["solution_steps"]]
    if isinstance(data.get("sub_questions"), list):
        for sq in data["sub_questions"]:
            if isinstance(sq, dict):
                sq["prompt"] = scrub_model_leaks(str(sq.get("prompt", "")))
                sq["answer"] = scrub_model_leaks(str(sq.get("answer", "")))
    if isinstance(data.get("marking_scheme"), list):
        for ms in data["marking_scheme"]:
            if isinstance(ms, dict):
                ms["step"] = scrub_model_leaks(str(ms.get("step", "")))
    return data


def _generate_deterministic_mock_candidate(
    slot: Dict[str, Any],
    passages: List[Dict[str, Any]],
    existing_concepts: List[str],
    refine_instruction: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministic NCERT-passage-grounded mock generator for automated CI/E2E tests.

    Never claims to be a real LLM call; callers record generation_mode='mock'.
    """
    p0 = passages[0]
    chapter = p0["chapter"]
    section = p0["section"]
    page = int(p0["page"])
    order = int(slot.get("slot_order", 1))
    qtype = slot["type"]
    marks = int(slot["marks"])

    # Pick unique seed offset so concept_ids never collide with existing_concepts
    seed = order
    while f"MOCK_{chapter[:3].upper()}_{qtype.upper()}_{seed}" in existing_concepts:
        seed += 1
    concept_id = f"MOCK_{chapter[:3].upper()}_{qtype.upper()}_{seed}"

    refine_note = f" [Refined: {refine_instruction[:40]}]" if refine_instruction else ""

    if "Quadratic" in chapter:
        r1, r2 = seed + 1, seed + 3
        b_coef = -(r1 + r2)
        c_coef = r1 * r2
        contexts = [
            f"A rectangular solar panel layout obeys the quadratic equation x² {b_coef:+d}x {c_coef:+d} = 0.{refine_note} Find its roots.",
            f"For a projectile height model, solve x² {b_coef:+d}x {c_coef:+d} = 0 by factorisation.{refine_note}",
            f"Determine the discriminant and roots of the quadratic model x² {b_coef:+d}x {c_coef:+d} = 0.{refine_note}",
            f"A bridge arch span satisfies x² {b_coef:+d}x {c_coef:+d} = 0.{refine_note} Compute the real values of x.",
        ]
        base_q = contexts[seed % len(contexts)]
        ans = f"{r1}, {r2}"
        steps = [
            f"Given quadratic equation: x² {b_coef:+d}x {c_coef:+d} = 0",
            f"Factorising: (x - {r1})(x - {r2}) = 0",
            f"Therefore x = {r1} or x = {r2}.",
        ]
        opts = [f"(A) {r1}, {r2}", f"(B) {r1+1}, {r2}", f"(C) -{r1}, {r2}", f"(D) {r1}, -{r2}"]
        correct_opt = "A"
    elif "Arithmetic" in chapter:
        a_val = 4 + seed
        d_val = 3 + (seed % 4)
        n_val = 8 + (seed % 5)
        nth = a_val + (n_val - 1) * d_val
        contexts = [
            f"In a weekly savings plan modeled by the AP {a_val}, {a_val + d_val}, {a_val + 2 * d_val}, ...,{refine_note} find the {n_val}th term.",
            f"An auditorium seating sequence follows {a_val}, {a_val + d_val}, {a_val + 2 * d_val}, ...{refine_note} Calculate the {n_val}th term.",
            f"A marathon runner increases daily distance as {a_val}, {a_val + d_val}, {a_val + 2 * d_val}, ... km.{refine_note} Find the {n_val}th term.",
            f"A library book acquisition pattern forms {a_val}, {a_val + d_val}, {a_val + 2 * d_val}, ...{refine_note} Determine the {n_val}th term.",
        ]
        base_q = contexts[seed % len(contexts)]
        ans = str(nth)
        steps = [
            f"Here first term a = {a_val} and common difference d = {d_val}.",
            f"Using a_n = a + (n - 1)d: a_{n_val} = {a_val} + ({n_val} - 1)×{d_val} = {nth}.",
        ]
        opts = [f"(A) {nth - d_val}", f"(B) {nth}", f"(C) {nth + d_val}", f"(D) {nth + 2 * d_val}"]
        correct_opt = "B"
    else:
        ad = 2 + (seed % 3)
        db = 4 + (seed % 3)
        ae = 3 + (seed % 4)
        ec_val = (ae * db) / ad
        ec_str = str(int(ec_val)) if ec_val == int(ec_val) else f"{ec_val:.2f}"
        contexts = [
            f"A surveyor maps a triangular plot ABC with boundary fence DE || BC where AD = {ad} m, DB = {db} m, and AE = {ae} m.{refine_note} Find EC.",
            f"In a roof truss triangle ABC, a horizontal brace DE || BC divides sides at AD = {ad} cm, DB = {db} cm, AE = {ae} cm.{refine_note} Calculate EC.",
            f"A kite frame ABC has crossbar DE || BC with AD = {ad} cm, DB = {db} cm, and AE = {ae} cm.{refine_note} Determine EC.",
            f"Two similar triangular ramps share parallel divider DE || BC with AD = {ad} m, DB = {db} m, AE = {ae} m.{refine_note} Find EC.",
        ]
        base_q = contexts[seed % len(contexts)]
        ans = ec_str
        steps = [
            "By Basic Proportionality Theorem (Theorem 6.1), AD / DB = AE / EC.",
            f"Substituting values: {ad}/{db} = {ae}/EC => EC = {ec_str} cm.",
        ]
        opts = [f"(A) {ec_str} cm", f"(B) {float(ec_str)+1:.1f} cm", f"(C) {float(ec_str)+2:.1f} cm", f"(D) {max(0.5, float(ec_str)-1):.1f} cm"]
        correct_opt = "A"

    if qtype == "assertion_reason":
        base_q = (
            f"Assertion (A): In {chapter}, the mathematical property from {section} holds for case #{seed}.{refine_note}\n"
            f"Reason (R): Substituting verified parameters in the NCERT identity confirms the relation."
        )
        opts = [
            "(A) Both Assertion (A) and Reason (R) are true and Reason (R) is the correct explanation of Assertion (A).",
            "(B) Both Assertion (A) and Reason (R) are true, but Reason (R) is not the correct explanation of Assertion (A).",
            "(C) Assertion (A) is true, but Reason (R) is false.",
            "(D) Assertion (A) is false, but Reason (R) is true.",
        ]
        correct_opt = "A"

    sub_questions = []
    marking_scheme = [{"step": "Correct method and final answer", "marks": marks}]
    if qtype == "case_based":
        sub_marks = slot.get("sub_question_marks") or [1, 1, 2]
        sub_questions = [
            {"label": "(i)", "prompt": f"Identify the governing formula from {section}.", "marks": sub_marks[0], "answer": "Formula stated"},
            {"label": "(ii)", "prompt": "Compute the primary parameter for the scenario.", "marks": sub_marks[1], "answer": ans},
            {"label": "(iii)", "prompt": "Verify and interpret the final mathematical value.", "marks": sub_marks[2], "answer": f"Verified {ans}"},
        ]
        marking_scheme = [
            {"step": "Part (i)", "marks": sub_marks[0]},
            {"step": "Part (ii)", "marks": sub_marks[1]},
            {"step": "Part (iii)", "marks": sub_marks[2]},
        ]
    elif marks >= 2:
        marking_scheme = [
            {"step": "Formula / setup", "marks": 1},
            {"step": "Calculation and verified result", "marks": marks - 1},
        ]

    return {
        "question": base_q,
        "question_type": qtype,
        "marks": marks,
        "difficulty": slot["difficulty"],
        "chapter": chapter,
        "section": section,
        "page": page,
        "options": opts if qtype in ("mcq", "assertion_reason") else [],
        "sub_questions": sub_questions,
        "correct_answer": correct_opt if qtype in ("mcq", "assertion_reason") else ans,
        "solution_steps": steps,
        "marking_scheme": marking_scheme,
        "concept_id": concept_id,
    }


def _call_llm(user_prompt: str) -> str:
    settings = get_settings()
    provider = _clean_secret(settings.llm_provider).lower()
    model = _clean_secret(settings.llm_model)
    last_exc: Optional[Exception] = None

    for attempt in range(2):
        try:
            if provider == "gemini":
                api_key = _clean_secret(settings.gemini_api_key)
                if not api_key:
                    raise RuntimeError("Missing API key")
                from google import genai
                from google.genai import types

                client = genai.Client(
                    api_key=api_key,
                    http_options=types.HttpOptions(timeout=max(5000, int(settings.ai_timeout_seconds * 1000))),
                )
                cfg_kwargs: Dict[str, Any] = {
                    "system_instruction": SYSTEM_PROMPT,
                    "temperature": 0.6,
                    "response_mime_type": "application/json",
                }
                if "2.5" in model and hasattr(types, "ThinkingConfig"):
                    cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
                resp = client.models.generate_content(
                    model=model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(**cfg_kwargs),
                )
                return resp.text or ""

            if provider == "openai":
                api_key = _clean_secret(settings.openai_api_key)
                if not api_key:
                    raise RuntimeError("Missing API key")
                from openai import OpenAI

                client = OpenAI(api_key=api_key, timeout=settings.ai_timeout_seconds)
                resp = client.chat.completions.create(
                    model=model,
                    temperature=0.6,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                return resp.choices[0].message.content or ""

            if provider == "groq":
                api_key = _clean_secret(settings.groq_api_key)
                if not api_key:
                    raise RuntimeError("Missing API key")
                from groq import Groq

                client = Groq(api_key=api_key, timeout=settings.ai_timeout_seconds)
                resp = client.chat.completions.create(
                    model=model,
                    temperature=0.6,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                return resp.choices[0].message.content or ""

            if provider == "anthropic":
                api_key = _clean_secret(settings.anthropic_api_key)
                if not api_key:
                    raise RuntimeError("Missing API key")
                from anthropic import Anthropic

                client = Anthropic(api_key=api_key, timeout=settings.ai_timeout_seconds)
                resp = client.messages.create(
                    model=model,
                    max_tokens=1500,
                    system=SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                return resp.content[0].text if resp.content else ""

            raise RuntimeError("Unsupported provider configuration")
        except Exception as exc:
            last_exc = exc
            err_l = str(exc).lower()
            is_transient = any(tok in err_l for tok in ("429", "resource_exhausted", "503", "unavailable", "timeout"))
            if attempt == 0 and is_transient:
                time.sleep(1.5)
                continue
            raise RuntimeError(generic_error_message()) from exc

    raise RuntimeError(generic_error_message()) from last_exc


def generate_question_candidate(
    slot: Dict[str, Any],
    passages: List[Dict[str, Any]],
    existing_concepts: List[str],
    retry_feedback: Optional[str] = None,
) -> Dict[str, Any]:
    settings = get_settings()
    if settings.ai_mock_mode:
        return _generate_deterministic_mock_candidate(slot, passages, existing_concepts)

    prompt = build_generation_prompt(slot, passages, existing_concepts, retry_feedback)
    raw = _call_llm(prompt)
    parsed = _extract_json_object(raw)
    return _scrub_candidate(parsed)


def refine_question_candidate(
    current_question: Dict[str, Any],
    instruction: str,
    passages: List[Dict[str, Any]],
    existing_concepts: List[str],
) -> Dict[str, Any]:
    settings = get_settings()
    if settings.ai_mock_mode:
        slot = {
            "slot_order": 99,
            "type": current_question["question_type"],
            "marks": current_question["marks"],
            "difficulty": current_question["difficulty"],
        }
        return _generate_deterministic_mock_candidate(
            slot, passages, existing_concepts, refine_instruction=instruction
        )

    prompt = build_refine_prompt(current_question, instruction, passages, existing_concepts)
    raw = _call_llm(prompt)
    parsed = _extract_json_object(raw)
    return _scrub_candidate(parsed)
