"""Extended backend API, ingestion, NCERT Auto-Fetch, RAG trace, AI health, and admin tests."""

import json
from pathlib import Path
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db import Base, get_db  # noqa: E402
from app.ingestion.ncert_auto_fetch import (  # noqa: E402
    discover_class10_maths_catalogue,
    is_authorized_ncert_url,
)
from app.ingestion.pdf_extractor import extract_pdf_pages  # noqa: E402
from app.main import app  # noqa: E402
from app.services.ai_health_service import get_ai_health_summary, run_connectivity_check  # noqa: E402
from app.services.template_service import seed_templates_from_disk  # noqa: E402


@pytest.fixture()
def api_client(tmp_path):
    db_file = tmp_path / "test_extended.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    seed_templates_from_disk(db)
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSession
    app.dependency_overrides.clear()


def test_chapters_and_templates_endpoints(api_client):
    client, _ = api_client

    ch_resp = client.get("/api/chapters")
    assert ch_resp.status_code == 200
    chapters = ch_resp.json()
    assert len(chapters) == 14
    assert any(c["name"] == "Quadratic Equations" for c in chapters)

    tpl_resp = client.get("/api/templates")
    assert tpl_resp.status_code == 200
    tpl_ids = {t["template_id"] for t in tpl_resp.json()}
    assert {"cbse_board", "unit_test", "practice_sheet"}.issubset(tpl_ids)

    # Create custom template
    new_tpl = client.post(
        "/api/templates",
        json={
            "name": "Quick Quiz",
            "total_marks": 5,
            "sections": [{"name": "A", "marks_per_question": 1, "question_types": {"mcq": 5}}],
        },
    )
    assert new_tpl.status_code == 200
    assert new_tpl.json()["total_marks"] == 5


def test_paper_validation_errors_and_teacher_crud(api_client, monkeypatch):
    client, TestingSession = api_client
    monkeypatch.setenv("AI_MOCK_MODE", "true")
    get_settings.cache_clear()

    try:
        # Invalid empty chapters -> 422
        bad_req = client.post("/api/papers", json={"template_id": "unit_test", "selected_chapters": []})
        assert bad_req.status_code == 422

        # Unknown template -> 400
        bad_tpl = client.post("/api/papers", json={"template_id": "nonexistent", "selected_chapters": ["Triangles"]})
        assert bad_tpl.status_code == 400

        # Valid paper generation using explicit Mock Mode + mocked retriever passages
        sample_passages = [
            {
                "chunk_id": "AP_001",
                "chapter": "Arithmetic Progressions",
                "section": "5.3 nth Term of an AP",
                "page": 58,
                "kind": "explanation",
                "score": 0.89,
                "content": "nth term of an AP is a_n = a + (n - 1)d",
            }
        ]
        with patch("app.services.question_service.retrieve_passages", return_value=sample_passages):
            create_r = client.post(
                "/api/papers",
                json={
                    "template_id": "practice_sheet",
                    "selected_chapters": ["Arithmetic Progressions"],
                    "difficulty": "Medium",
                    "distribution": {"mcq": 2, "assertion_reason": 1},
                },
            )
            assert create_r.status_code == 200
            paper_id = create_r.json()["paper_id"]

            gen_r = client.post(f"/api/papers/{paper_id}/generate")
            assert gen_r.status_code == 200
            qs = gen_r.json()["questions"]
            assert len(qs) == 3

            q0 = qs[0]
            # Lock -> regenerate single must reject 409
            assert client.post(f"/api/questions/{q0['question_id']}/lock", json={"is_locked": True}).status_code == 200
            assert client.post(f"/api/questions/{q0['question_id']}/regenerate").status_code == 409

            # Unlock -> regenerate single succeeds
            assert client.post(f"/api/questions/{q0['question_id']}/lock", json={"is_locked": False}).status_code == 200
            assert client.post(f"/api/questions/{q0['question_id']}/regenerate").status_code == 200

            # Refine single succeeds
            ref_r = client.post(
                f"/api/questions/{q0['question_id']}/refine",
                json={"instruction": "Frame around a bus fare increase"},
            )
            assert ref_r.status_code == 200

            # Manual Edit + Delete
            patch_r = client.patch(f"/api/questions/{q0['question_id']}", json={"correct_answer": "B"})
            assert patch_r.status_code == 200
            assert patch_r.json()["correct_answer"] == "B"

            del_r = client.delete(f"/api/questions/{qs[2]['question_id']}")
            assert del_r.status_code == 200

        # Verify RAG traces were recorded with actual chunk IDs and mock mode flag
        traces_r = client.get("/api/admin/traces")
        assert traces_r.status_code == 200
        traces = traces_r.json()
        assert len(traces) >= 3
        assert traces[0]["context_passed_to_ai"] is True
        assert traces[0]["generation_mode"] == "mock"
        assert "AP_001" in traces[0]["source_chunk_ids"]
    finally:
        get_settings.cache_clear()


def test_ncert_auto_fetch_domain_guard_and_corrupt_pdf(tmp_path):
    assert is_authorized_ncert_url("https://ncert.nic.in/textbook/pdf/jemh104.pdf") is True
    assert is_authorized_ncert_url("https://evil.example.com/jemh104.pdf") is False
    assert is_authorized_ncert_url("http://ncert.nic.in/textbook/pdf/jemh104.pdf") is False

    cat = discover_class10_maths_catalogue(html='<a href="/textbook/pdf/jemh104.pdf">Ch 4</a>')
    assert len(cat["chapters"]) == 14
    assert all(is_authorized_ncert_url(c["url"]) for c in cat["chapters"])

    # Corrupt PDF handling
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"not a real pdf")
    with pytest.raises(Exception):
        extract_pdf_pages(bad_pdf)


def test_ai_health_and_admin_auth(api_client, monkeypatch):
    client, TestingSession = api_client
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("AI_MOCK_MODE", "false")
    get_settings.cache_clear()

    try:
        db = TestingSession()
        summary = get_ai_health_summary(db)
        assert summary["ai_configured"] is False
        assert summary["connection_status"] == "NOT CONFIGURED"
        chk = run_connectivity_check(db)
        assert chk["configured"] is False
        assert chk["connection_status"] == "NOT CONFIGURED"
        db.close()

        # Admin endpoints open when ADMIN_API_TOKEN is empty
        assert client.get("/api/admin/overview").status_code == 200
        assert client.get("/api/admin/ncert-sources").status_code == 200

        # Unauthorized access when ADMIN_API_TOKEN is set
        monkeypatch.setenv("ADMIN_API_TOKEN", "secret-admin-123")
        get_settings.cache_clear()
        assert client.get("/api/admin/overview").status_code == 401
        assert client.get("/api/admin/overview", headers={"X-Admin-Token": "secret-admin-123"}).status_code == 200
    finally:
        get_settings.cache_clear()
