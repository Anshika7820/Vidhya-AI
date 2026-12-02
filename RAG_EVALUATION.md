# End-to-End RAG & Grounded Generation Evaluation (`RAG_EVALUATION.md`)

**Candidate:** Anshika (Registration No: `12317053`)  
**Reference Metrics:** `backend/eval/full_metrics.json`

---

## 1. Retrieval Metrics (15 Gold Queries, Chapters 4–6)

| Metric | Strategy A (300/50) | Strategy B (500/100) |
|---|---|---|
| **Recall@5** | **0.9333** (14/15) | 0.9333 (14/15) |
| **Correct Page Retrieval Rate** | **93.3%** | 93.3% |
| **Mean Reciprocal Rank (MRR)** | **0.7000** | 0.6856 |
| **Chapter-Filtering Accuracy** | **100.0%** | 100.0% |
| **Source-Reference Completeness** | **100.0%** | 100.0% |
| **Empty-Context Refusal** | **Pass (0 chunks -> slot rejected)** | Pass |

---

## 2. Grounded Generation & Validation Scenarios (10 / 10 Passed)

Executed via `run_rag_scenarios()` in `backend/app/services/admin_service.py`:

| Scenario | Test Description | Result | Observed Evidence |
|---|---|---|---|
| **SCENARIO 1** | Select only Quadratic Equations | **PASS** | Retrieved 5 chunks; 100% `chapter == "Quadratic Equations"` |
| **SCENARIO 2** | Select only Arithmetic Progressions | **PASS** | Retrieved 5 chunks; 100% `chapter == "Arithmetic Progressions"` |
| **SCENARIO 3** | Select only Triangles | **PASS** | Retrieved 5 chunks; 100% `chapter == "Triangles"` |
| **SCENARIO 4** | Select all three focus chapters | **PASS** | Retrieved chunks retain exact source chapters (`Arithmetic Progressions`, `Quadratic Equations`, `Triangles`) |
| **SCENARIO 5** | Unsupported question with empty context | **PASS** | `source_check == "failed"`, returns `"Unable to generate a supported question for this slot from the selected chapters."` |
| **SCENARIO 6** | MCQ generation & SymPy answer check | **PASS** | 4 options verified; SymPy root substitution confirmed `x² - 7x + 10 = 0` roots `(2, 5)` |
| **SCENARIO 7** | Assertion-Reason validation | **PASS** | 4 CBSE A/R options + discriminant `D = (-6)² - 4(1)(9) = 0` verified |
| **SCENARIO 8** | Case-based `1+1+2` distribution | **PASS** | `marks_check == "passed"` for exact sub-question marks `[1, 1, 2]` summing to `4` |
| **SCENARIO 9** | Number-swapped textbook copy (`3x² - 7x + 2 = 0`) | **PASS** | `originality_check == "failed"` caught structural copy of NCERT Example 3 (`2x² - 5x + 3 = 0`) |
| **SCENARIO 10** | Genuinely new AP question | **PASS** | `originality_check == "passed"`, `overall_status != "rejected"` |

---

## 3. Provenance Tracing (`RagTraceModel`)

Every generation, regeneration, and refinement persists a `RagTraceModel` record linking:
- `trace_id`, `paper_id`, `question_id`, `slot_id`, `operation`
- `selected_chapters` & `retrieval_query`
- `retrieved_chunks` (actual `chunk_id`, `chapter`, `section`, `page`, `kind`, `score`, `excerpt`)
- `context_passed_to_ai` (`true`/`false`) & `source_chunk_ids`
- `generation_mode` (`"live"` or `"mock"`) & `validation_summary`

Teachers and reviewers can inspect every trace in **Admin → AI & RAG Monitoring → RAG Retrieval Traces**.
