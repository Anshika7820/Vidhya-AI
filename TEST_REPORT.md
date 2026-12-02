# Automated Test Report (`TEST_REPORT.md`)

**Candidate:** Anshika (Registration No: `12317053`)  
**Command Executed:** `python -m pytest backend/tests -v`

---

## Execution Summary

| Metric | Result |
|---|---|
| **Total Tests** | **13** |
| **Passed Tests** | **13** |
| **Failed Tests** | **0** |
| **Skipped Tests** | **0** |
| **Execution Time** | **106.65s** (`0:01:46`) |
| **Frontend Production Build (`npm run build`)** | **Passed** (`1.47s`, 37 modules) |

*(Note: AI-generation tests within the automated Pytest and Playwright suites execute in deterministic Mock Mode or with patched generation responses so CI runs deterministically without external LLM credentials.)*

---

## Executed Test Breakdown

| # | Test File & Case | Layer | Result |
|---|---|---|---|
| 1 | `test_api_and_e2e.py::test_chapters_and_templates_endpoints` | Backend API | **PASSED** |
| 2 | `test_api_and_e2e.py::test_paper_validation_errors_and_teacher_crud` | API + RAG Trace + Teacher Ops | **PASSED** |
| 3 | `test_api_and_e2e.py::test_ncert_auto_fetch_domain_guard_and_corrupt_pdf` | Ingestion + Auto-Fetch Guard | **PASSED** |
| 4 | `test_api_and_e2e.py::test_ai_health_and_admin_auth` | AI Health + Admin Auth | **PASSED** |
| 5 | `test_playwright_e2e.py::test_full_browser_e2e` | Playwright Chromium E2E | **PASSED** |
| 6 | `test_validation_and_security.py::test_originality_catches_number_swap_and_allows_new` | Validation (Check 1) | **PASSED** |
| 7 | `test_validation_and_security.py::test_duplicate_concept_check` | Validation (Check 2) | **PASSED** |
| 8 | `test_validation_and_security.py::test_chapter_and_marks_validation` | Validation (Checks 3 & 4) | **PASSED** |
| 9 | `test_validation_and_security.py::test_cbse_80_mark_paper_total_validation` | CBSE 80m Template Compliance | **PASSED** |
| 10 | `test_validation_and_security.py::test_sympy_math_verification` | SymPy Verification (Check 5) | **PASSED** |
| 11 | `test_validation_and_security.py::test_source_grounding_validation` | Source Grounding (Check 6) | **PASSED** |
| 12 | `test_validation_and_security.py::test_lock_and_regenerate_unlocked_and_pdf_export` | Lock/Regen + PDF Metadata | **PASSED** |
| 13 | `test_validation_and_security.py::test_security_model_leak_protection` | Prompt Injection & Leak Guard | **PASSED** |

---

## Additional Executed Verification Suites

- **Retrieval Evaluation (`backend/eval/run_full_suite_metrics.py`):** Strategy A `Recall@5 = 0.9333 (14/15)`, `MRR = 0.7000`, `Chapter-Filtering = 100.0%`.
- **10 Grounded RAG Scenarios:** `10 / 10` passed.
- **20-Pair Copy Check:** `9 / 10` copies caught, `0 / 10` false positives.
- **12-Case Model Leak Suite:** `12 / 12` passed (`0` leaked terms across API/PDFs).
- **NCERT Auto-Fetch Portal Verification:** `14 / 14` chapters hash-verified against `https://ncert.nic.in/textbook.php` (`status: success`, `portal_reachable: true`).
