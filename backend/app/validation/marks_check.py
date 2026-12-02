"""Checks 3 & 4: Selected chapter validation and exact marks/template compliance."""

from typing import Any, Dict, List, Optional


def check_chapter_allowed(chapter: str, selected_chapters: List[str]) -> Dict[str, Any]:
    allowed_norm = {c.strip().lower() for c in selected_chapters}
    if chapter.strip().lower() in allowed_norm:
        return {"status": "passed", "reason": f"Chapter '{chapter}' is within selected chapters."}
    return {
        "status": "failed",
        "reason": f"Chapter '{chapter}' is NOT in teacher's selected chapters: {selected_chapters}.",
    }


def check_slot_marks(
    marks: int,
    expected_marks: int,
    question_type: str,
    expected_type: str,
    options: List[str],
    sub_questions: List[Dict[str, Any]],
    expected_sub_marks: Optional[List[int]] = None,
    marking_scheme: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    if int(marks) != int(expected_marks):
        return {
            "status": "failed",
            "reason": f"Marks mismatch: expected {expected_marks}, got {marks}.",
        }

    if question_type.lower() != expected_type.lower():
        return {
            "status": "failed",
            "reason": f"Question type mismatch: expected {expected_type}, got {question_type}.",
        }

    if expected_type.lower() in ("mcq", "assertion_reason"):
        if len(options) != 4:
            return {
                "status": "failed",
                "reason": f"{expected_type} must have exactly 4 options; got {len(options)}.",
            }

    if expected_type.lower() == "case_based" and expected_sub_marks:
        actual_sub_marks = [int(sq.get("marks", 0)) for sq in sub_questions]
        if actual_sub_marks != expected_sub_marks:
            return {
                "status": "failed",
                "reason": f"Case-based sub-question marks {actual_sub_marks} do not match required {expected_sub_marks}.",
            }

    if marking_scheme:
        scheme_sum = sum(float(step.get("marks", 0)) for step in marking_scheme)
        if abs(scheme_sum - float(expected_marks)) > 0.01:
            return {
                "status": "failed",
                "reason": f"Marking scheme sum ({scheme_sum}) does not equal slot marks ({expected_marks}).",
            }

    return {"status": "passed", "reason": "Marks, type, and structure match template slot."}


def validate_paper_totals(
    questions: List[Dict[str, Any]],
    template: Dict[str, Any],
    distribution_override: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Verify full-paper total marks, section counts, and question-type distribution."""
    expected_total = int(template["total_marks"])
    if template.get("configurable_question_count") and distribution_override:
        expected_total = sum(int(v) for v in distribution_override.values())

    actual_total = sum(int(q.get("marks", 0)) for q in questions)
    if actual_total != expected_total:
        return {
            "passed": False,
            "expected_total": expected_total,
            "actual_total": actual_total,
            "reason": f"Total paper marks {actual_total} != expected {expected_total}.",
        }

    # Check section counts for fixed templates
    if not template.get("configurable_question_count"):
        for sec in template.get("sections", []):
            sec_name = sec["name"]
            sec_qs = [q for q in questions if q.get("section") == sec_name]
            expected_count = sum(sec.get("question_types", {}).values())
            if len(sec_qs) != expected_count:
                return {
                    "passed": False,
                    "expected_total": expected_total,
                    "actual_total": actual_total,
                    "reason": f"Section {sec_name} has {len(sec_qs)} questions; expected {expected_count}.",
                }
            for qtype, qcount in sec.get("question_types", {}).items():
                actual_qtype_count = sum(
                    1 for q in sec_qs if q.get("question_type", "").lower() == qtype.lower()
                )
                if actual_qtype_count != qcount:
                    return {
                        "passed": False,
                        "expected_total": expected_total,
                        "actual_total": actual_total,
                        "reason": f"Section {sec_name} has {actual_qtype_count} {qtype}; expected {qcount}.",
                    }

    return {
        "passed": True,
        "expected_total": expected_total,
        "actual_total": actual_total,
        "reason": f"Exact paper total ({actual_total} marks) and all section counts verified.",
    }
