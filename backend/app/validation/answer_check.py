"""Check 5: Independent mathematical answer verification using SymPy and Python."""

import re
from typing import Any, Dict, List, Optional, Tuple
import sympy as sp
from sympy.parsing.sympy_parser import (
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

TRANSFORMATIONS = standard_transformations + (implicit_multiplication_application,)


def _clean_math_expr(expr: str) -> str:
    s = expr.strip()
    s = s.replace("²", "^2").replace("³", "^3").replace("−", "-").replace("×", "*")
    s = s.replace("^", "**")
    s = re.sub(r"√\s*(\d+|[a-zA-Z])", r"sqrt(\1)", s)
    s = re.sub(r"√\s*\(([^)]+)\)", r"sqrt(\1)", s)
    return s


def _extract_numbers(text: str) -> List[sp.Expr]:
    cleaned = _clean_math_expr(text)
    nums: List[sp.Expr] = []
    for tok in re.findall(r"-?\d+(?:/\d+|\.\d+)?", cleaned):
        try:
            nums.append(sp.nsimplify(tok))
        except Exception:
            pass
    return nums


def _resolve_claimed_answer_text(correct_answer: str, options: List[str]) -> str:
    ans = correct_answer.strip()
    # Map option letter A/B/C/D or (A)/(B)/(C)/(D) to option text if applicable
    m = re.match(r"^\(?([A-Da-d])\)?\.?$", ans)
    if m and options and len(options) == 4:
        idx = ord(m.group(1).upper()) - ord("A")
        opt = options[idx]
        # Strip leading "(A) " or "A) " or "A. "
        opt = re.sub(r"^\(?[A-Da-d]\)?[.):\s]+", "", opt).strip()
        return opt
    return ans


def _verify_quadratic(question_text: str, claimed_text: str) -> Optional[Dict[str, Any]]:
    """Verify roots or discriminant for quadratic equations found in question_text."""
    # Look for equation pattern containing variable^2 or ² and '='
    norm_q = _clean_math_expr(question_text)
    eq_match = re.search(
        r"([+-]?\s*(?:\d*\s*\*?\s*)?[a-zA-Z]\*\*2[^=.\n]{0,60})=\s*([^,\n.?]+)",
        norm_q,
    )
    if not eq_match:
        return None

    lhs_str, rhs_str = eq_match.group(1), eq_match.group(2)
    # Identify variable (allow coefficient like 2x**2 without word boundary before x)
    var_matches = re.findall(r"([a-zA-Z])\*\*2", lhs_str)
    if not var_matches:
        return None
    var_sym = sp.Symbol(var_matches[0], real=True)
    try:
        lhs = parse_expr(lhs_str, local_dict={var_sym.name: var_sym}, transformations=TRANSFORMATIONS)
        rhs = parse_expr(rhs_str, local_dict={var_sym.name: var_sym}, transformations=TRANSFORMATIONS)
        poly_expr = sp.expand(lhs - rhs)
        poly = sp.Poly(poly_expr, var_sym)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        disc = sp.simplify(b**2 - 4 * a * c)
        roots = sp.solve(poly_expr, var_sym)
    except Exception:
        return None

    q_lower = question_text.lower()
    ans_lower = claimed_text.lower()

    # Case A: Discriminant question
    if "discriminant" in q_lower and "nature" not in q_lower:
        claimed_nums = _extract_numbers(claimed_text)
        if claimed_nums:
            if any(sp.simplify(num - disc) == 0 for num in claimed_nums):
                return {
                    "status": "passed",
                    "method": "sympy_quadratic_discriminant",
                    "reason": f"Discriminant D = {disc} independently verified.",
                }
            return {
                "status": "failed",
                "method": "sympy_quadratic_discriminant",
                "reason": f"Discriminant mismatch: expected D = {disc}, claimed '{claimed_text}'.",
            }

    # Case B: Nature of roots question
    if "nature of" in q_lower or "real roots" in q_lower or "equal roots" in q_lower:
        if disc > 0 and ("distinct" in ans_lower or "two real" in ans_lower or "unequal" in ans_lower):
            return {
                "status": "passed",
                "method": "sympy_discriminant_nature",
                "reason": f"D = {disc} > 0 matches two distinct real roots.",
            }
        if disc == 0 and ("equal" in ans_lower or "coincident" in ans_lower):
            return {
                "status": "passed",
                "method": "sympy_discriminant_nature",
                "reason": "D = 0 matches two equal real roots.",
            }
        if disc < 0 and ("no real" in ans_lower or "imaginary" in ans_lower):
            return {
                "status": "passed",
                "method": "sympy_discriminant_nature",
                "reason": f"D = {disc} < 0 matches no real roots.",
            }

    # Case C: Roots verification by substitution
    claimed_clean = _clean_math_expr(claimed_text)
    # Extract numbers or expressions after '=' or separated by ',' / 'and'
    claimed_clean = re.sub(r"[a-zA-Z]\s*=\s*", "", claimed_clean)
    parts = [p.strip() for p in re.split(r",|\band\b|;", claimed_clean) if p.strip()]
    parsed_claimed: List[sp.Expr] = []
    for p in parts:
        try:
            val = parse_expr(p, transformations=TRANSFORMATIONS)
            if val.is_number:
                parsed_claimed.append(sp.simplify(val))
        except Exception:
            pass

    if parsed_claimed and roots:
        # Verify every claimed root satisfies poly_expr == 0
        all_satisfy = all(sp.simplify(poly_expr.subs(var_sym, r)) == 0 for r in parsed_claimed)
        if all_satisfy:
            return {
                "status": "passed",
                "method": "sympy_root_substitution",
                "reason": f"Substituted roots {parsed_claimed} satisfy {poly_expr} = 0.",
            }
        return {
            "status": "failed",
            "method": "sympy_root_substitution",
            "reason": f"Claimed root(s) {parsed_claimed} do not satisfy {poly_expr} = 0 (actual roots: {roots}).",
        }

    return None


def _verify_ap(question_text: str, claimed_text: str) -> Optional[Dict[str, Any]]:
    """Verify AP nth term or sum of n terms when explicit sequence/parameters are present."""
    q_lower = question_text.lower()
    seq_match = re.search(
        r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)",
        question_text,
    )
    a_val = None
    d_val = None
    if seq_match:
        t1 = sp.nsimplify(seq_match.group(1))
        t2 = sp.nsimplify(seq_match.group(2))
        t3 = sp.nsimplify(seq_match.group(3))
        if sp.simplify((t2 - t1) - (t3 - t2)) == 0:
            a_val = t1
            d_val = t2 - t1
    else:
        a_m = re.search(r"\ba\s*=\s*(-?\d+(?:/\d+|\.\d+)?)", question_text)
        d_m = re.search(r"\bd\s*=\s*(-?\d+(?:/\d+|\.\d+)?)", question_text)
        if a_m and d_m:
            a_val = sp.nsimplify(a_m.group(1))
            d_val = sp.nsimplify(d_m.group(1))

    if a_val is None or d_val is None:
        return None

    # Check common difference query
    if "common difference" in q_lower:
        claimed_nums = _extract_numbers(claimed_text)
        if claimed_nums:
            if any(sp.simplify(c - d_val) == 0 for c in claimed_nums):
                return {
                    "status": "passed",
                    "method": "sympy_ap_common_difference",
                    "reason": f"Common difference d = {d_val} verified.",
                }
            return {
                "status": "failed",
                "method": "sympy_ap_common_difference",
                "reason": f"Common difference mismatch: expected d = {d_val}, got {claimed_nums}.",
            }

    # Check nth term or sum of first n terms
    n_m = re.search(r"\b(\d+)(?:st|nd|rd|th)\s+term", q_lower)
    sum_m = re.search(r"sum\s+of\s+(?:the\s+)?(?:first\s+)?(\d+)\s+terms", q_lower)
    claimed_nums = _extract_numbers(claimed_text)
    if not claimed_nums:
        return None

    if sum_m:
        n = int(sum_m.group(1))
        expected_sn = sp.simplify(sp.Rational(n, 2) * (2 * a_val + (n - 1) * d_val))
        if any(sp.simplify(c - expected_sn) == 0 for c in claimed_nums):
            return {
                "status": "passed",
                "method": "sympy_ap_sum",
                "reason": f"S_{n} = {expected_sn} verified using n/2[2a + (n-1)d].",
            }
        return {
            "status": "failed",
            "method": "sympy_ap_sum",
            "reason": f"AP sum mismatch: expected S_{n} = {expected_sn}, claimed {claimed_nums}.",
        }

    if n_m:
        n = int(n_m.group(1))
        expected_an = sp.simplify(a_val + (n - 1) * d_val)
        if any(sp.simplify(c - expected_an) == 0 for c in claimed_nums):
            return {
                "status": "passed",
                "method": "sympy_ap_nth_term",
                "reason": f"a_{n} = {expected_an} verified using a + (n-1)d.",
            }
        return {
            "status": "failed",
            "method": "sympy_ap_nth_term",
            "reason": f"AP nth-term mismatch: expected a_{n} = {expected_an}, claimed {claimed_nums}.",
        }

    return None


def _verify_triangles(question_text: str, claimed_text: str) -> Optional[Dict[str, Any]]:
    """Verify BPT / similarity / area ratio / Pythagoras numeric relations when explicit."""
    q_lower = question_text.lower()
    claimed_nums = _extract_numbers(claimed_text)
    if not claimed_nums:
        return None

    # Area ratio from side ratio (e.g. "sides ... in the ratio 3 : 5" -> area ratio 9 : 25)
    ratio_m = re.search(r"ratio\s+(?:of\s+[^0-9]{0,30})?(\d+)\s*:\s*(\d+)", q_lower)
    if ratio_m and ("area" in q_lower and "similar" in q_lower):
        s1, s2 = int(ratio_m.group(1)), int(ratio_m.group(2))
        ans_ratio = re.search(r"(\d+)\s*:\s*(\d+)", claimed_text)
        if ans_ratio:
            a1, a2 = int(ans_ratio.group(1)), int(ans_ratio.group(2))
            if sp.Rational(a1, a2) == sp.Rational(s1**2, s2**2):
                return {
                    "status": "passed",
                    "method": "sympy_triangle_area_ratio",
                    "reason": f"Area ratio {a1}:{a2} equals ({s1}:{s2})^2.",
                }
            return {
                "status": "failed",
                "method": "sympy_triangle_area_ratio",
                "reason": f"Area ratio mismatch: expected {s1**2}:{s2**2}, claimed {a1}:{a2}.",
            }

    # BPT explicit AD, DB, AE, EC check
    seg_vals: Dict[str, sp.Expr] = {}
    for seg in ("AD", "DB", "BD", "AE", "EC", "CE"):
        m = re.search(rf"\b{seg}\s*=\s*(\d+(?:\.\d+)?)", question_text)
        if m:
            seg_vals[seg] = sp.nsimplify(m.group(1))
    db = seg_vals.get("DB") or seg_vals.get("BD")
    ec = seg_vals.get("EC") or seg_vals.get("CE")
    ad = seg_vals.get("AD")
    ae = seg_vals.get("AE")
    if ad is not None and db is not None and ae is not None and ec is None:
        expected_ec = sp.simplify(ae * db / ad)
        if any(sp.simplify(c - expected_ec) == 0 for c in claimed_nums):
            return {
                "status": "passed",
                "method": "sympy_bpt_ratio",
                "reason": f"BPT segment EC = {expected_ec} verified (AD/DB = AE/EC).",
            }
        return {
            "status": "failed",
            "method": "sympy_bpt_ratio",
            "reason": f"BPT segment mismatch: expected EC = {expected_ec}, claimed {claimed_nums}.",
        }

    return None


def verify_math_answer(
    chapter: str,
    question_text: str,
    correct_answer: str,
    options: Optional[List[str]] = None,
    question_type: str = "",
) -> Dict[str, Any]:
    """Independently verify mathematical answers where parseable; flag otherwise."""
    options = options or []
    claimed_text = _resolve_claimed_answer_text(correct_answer, options)

    if not claimed_text:
        return {
            "status": "failed",
            "method": "empty_check",
            "reason": "Correct answer is empty.",
        }

    # Check MCQ option consistency first
    if question_type.lower() in ("mcq", "assertion_reason") and options:
        ans_clean = correct_answer.strip()
        if not re.match(r"^\(?[A-Da-d]\)?\.?$", ans_clean) and ans_clean not in options:
            # Check if ans matches stripped option text
            stripped_opts = [re.sub(r"^\(?[A-Da-d]\)?[.):\s]+", "", o).strip() for o in options]
            if ans_clean not in stripped_opts:
                return {
                    "status": "failed",
                    "method": "mcq_option_match",
                    "reason": "Correct answer does not match any of the four options.",
                }

    ch_lower = chapter.lower()
    if "quadratic" in ch_lower:
        res = _verify_quadratic(question_text, claimed_text)
        if res:
            return res
    elif "arithmetic" in ch_lower:
        res = _verify_ap(question_text, claimed_text)
        if res:
            return res
    elif "triangle" in ch_lower:
        res = _verify_triangles(question_text, claimed_text)
        if res:
            return res

    # Fallback: try quadratic/AP parsers regardless of chapter label, or honest flag
    for parser_fn in (_verify_quadratic, _verify_ap, _verify_triangles):
        res = parser_fn(question_text, claimed_text)
        if res:
            return res

    # Honest reporting: never claim symbolic pass if the word problem/proof could not be parsed reliably
    return {
        "status": "flagged",
        "method": "symbolic_unparsed",
        "reason": "Word problem or proof structure requires teacher/manual verification; not blindly marked verified.",
    }
