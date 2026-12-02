"""Server-side AI health and connectivity verification service.

Never reveals provider names, model names, or API keys in any response.
"""

from datetime import datetime, timezone
import json
import time
from typing import Any, Dict
import uuid
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import AiHealthEventModel
from app.generation.question_generator import _call_llm, _extract_json_object, is_ai_configured
from app.security import scrub_model_leaks


def record_ai_event(
    db: Session,
    mode: str,
    success: bool,
    latency_ms: float,
    error_category: str = "",
) -> None:
    try:
        db.add(
            AiHealthEventModel(
                event_id=f"aih_{uuid.uuid4().hex[:10]}",
                mode=mode,
                success=success,
                latency_ms=round(float(latency_ms), 2),
                error_category=scrub_model_leaks(error_category)[:120],
                created_at=datetime.now(timezone.utc),
            )
        )
        db.flush()
    except Exception:
        db.rollback()


def _classify_safe_ai_error(exc: Exception) -> tuple[str, str]:
    """Return a sanitized (category, safe_message) without ever leaking model, provider, or keys."""
    root = exc.__cause__ or exc
    txt = scrub_model_leaks(f"{type(root).__name__}: {root}").lower()
    if any(k in txt for k in ("api_key_invalid", "api key not valid", "invalid api key", "401", "403", "unauthorized", "permission")):
        return "invalid_api_key", "AI API key was rejected. Verify your API key in server environment settings."
    if any(k in txt for k in ("429", "resource_exhausted", "quota", "rate limit", "too many requests")):
        return "quota_exceeded", "AI API quota or rate limit exceeded. Wait briefly, check quota, or set AI_MOCK_MODE=true."
    if any(k in txt for k in ("404", "not_found", "not found", "unsupported")):
        return "model_unavailable", "Configured AI model is unavailable for this API key."
    if "timeout" in txt or "timed out" in txt:
        return "timeout", "AI request timed out. Please retry."
    return "connection_or_timeout", "Live AI connectivity check failed. Verify API key and network access."


def run_connectivity_check(db: Session) -> Dict[str, Any]:
    """Perform a minimal structured JSON verification request if credentials are configured."""
    settings = get_settings()
    configured = is_ai_configured()

    if not configured:
        return {
            "configured": False,
            "mock_mode": bool(settings.ai_mock_mode),
            "connection_status": "NOT CONFIGURED",
            "json_valid": False,
            "latency_ms": 0.0,
            "message": "Server-side AI credentials are not configured in backend/.env.",
        }

    t0 = time.perf_counter()
    try:
        raw = _call_llm(
            'Return ONLY valid JSON: {"status": "ready", "sample_sum": 5, "verified": true}'
        )
        parsed = _extract_json_object(raw)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        json_ok = isinstance(parsed, dict) and parsed.get("sample_sum") == 5
        record_ai_event(db, mode="live", success=json_ok, latency_ms=elapsed_ms)
        return {
            "configured": True,
            "mock_mode": bool(settings.ai_mock_mode),
            "connection_status": "CONNECTED" if json_ok else "DEGRADED",
            "json_valid": json_ok,
            "latency_ms": round(elapsed_ms, 2),
            "message": "Live AI service responded with valid structured JSON."
            if json_ok
            else "Live AI responded, but JSON schema verification failed.",
        }
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        category, safe_msg = _classify_safe_ai_error(exc)
        record_ai_event(db, mode="live", success=False, latency_ms=elapsed_ms, error_category=category)
        return {
            "configured": True,
            "mock_mode": bool(settings.ai_mock_mode),
            "connection_status": "UNREACHABLE",
            "json_valid": False,
            "latency_ms": round(elapsed_ms, 2),
            "message": safe_msg,
        }


def get_ai_health_summary(db: Session) -> Dict[str, Any]:
    settings = get_settings()
    configured = is_ai_configured()
    events = (
        db.query(AiHealthEventModel)
        .order_by(AiHealthEventModel.created_at.desc())
        .limit(200)
        .all()
    )
    live_events = [e for e in events if e.mode == "live"]
    last_ok = next((e for e in live_events if e.success), None)
    last_fail = next((e for e in live_events if not e.success), None)

    total_live = len(live_events)
    ok_live = sum(1 for e in live_events if e.success)
    err_live = total_live - ok_live
    avg_latency = round(sum(e.latency_ms for e in live_events) / total_live, 2) if total_live else 0.0
    success_rate = round((ok_live / total_live) * 100.0, 1) if total_live else 0.0

    if not configured:
        status_label = "NOT CONFIGURED (Mock Mode Active)" if settings.ai_mock_mode else "NOT CONFIGURED"
    elif last_ok and (not last_fail or last_ok.created_at >= last_fail.created_at):
        status_label = "CONNECTED"
    elif last_fail:
        status_label = "ERROR"
    else:
        status_label = "CONFIGURED (Unverified)"

    return {
        "ai_configured": configured,
        "mock_mode_enabled": bool(settings.ai_mock_mode),
        "connection_status": status_label,
        "last_successful_request": last_ok.created_at.isoformat() if last_ok else None,
        "last_failed_request": last_fail.created_at.isoformat() if last_fail else None,
        "average_response_time_ms": avg_latency,
        "error_count": err_live,
        "live_request_count": total_live,
        "mock_request_count": sum(1 for e in events if e.mode == "mock"),
        "generation_success_rate": success_rate,
    }
