# Vidhya — NCERT Class 10 Mathematics RAG Question Paper Generator

**Candidate:** Anshika (Registration Number: `12317053`)  
**Assigned Focus Chapters:** Chapter 4 – Quadratic Equations, Chapter 5 – Arithmetic Progressions, Chapter 6 – Triangles *(All 14 NCERT Class 10 Maths chapters supported)*

---

## 1. Overview & Problem Statement

Vidhya is an AI-powered, retrieval-grounded question paper generator for **CBSE Class 10 Mathematics (NCERT)**. Rather than asking an LLM to invent unverified questions from memory, the system ingests all 14 official NCERT chapters, separates conceptual knowledge chunks from a protected "don't-copy" textbook question bank, retrieves strictly from teacher-selected chapters, records full RAG provenance traces, enforces 6 validation checks in Python/SymPy code, supports teacher lock/regenerate/refine workflows, and exports clean Question Paper and Answer Key PDFs without exposing any AI provider or model identifiers.

---

## 2. Key Features

- **NCERT Auto-Fetch & Idempotent Ingestion:** Discovers and downloads official Class X Mathematics PDFs from [https://ncert.nic.in/textbook.php](https://ncert.nic.in/textbook.php), verifies SHA-256 hashes, preserves math symbols (`²`, `≤`, `≥`, `π`, `θ`, `∠`, `Δ`), separates knowledge chunks (`explanation`, `worked example`, `exercise question`, `end-of-chapter summary or exercise`) from textbook questions, and avoids duplicate indexing on re-runs.
- **Dual ChromaDB Collections:** `ncert_knowledge_A` (300 tokens / 50 overlap) and `ncert_knowledge_B` (500 tokens / 100 overlap) isolated from `ncert_textbook_questions` (366 protected NCERT questions).
- **Data-Driven Paper Templates:** JSON templates in `templates/` (`cbse_board.json` 80 marks / 38 questions with `1+1+2` case-based sub-questions, `unit_test.json` 25 marks, `practice_sheet.json` customizable MCQ + Assertion-Reason).
- **6-Check Python & SymPy Validation Engine (`backend/app/validation/`):**
  1. Multi-signal originality check (text similarity, non-numeric token Jaccard, `<NUM>`/`<VAR>` structural skeleton, and semantic embedding similarity) catching number-swapped textbook copies.
  2. Duplicate concept check (`concept_id` + pairwise cosine similarity).
  3. Selected chapter enforcement.
  4. Exact marks, section count, and sub-question marks validation.
  5. Independent mathematical verification via SymPy (quadratic roots/discriminant, AP $n$th term and sum, BPT/area ratios) with honest `"flagged"` status for unparseable proofs/word problems.
  6. Source grounding check verifying cited chapter, section, and page appear in retrieved chunks.
- **Teacher Review & PDF Export:** Like & lock questions, regenerate single slots, refine with prompt-injection protection, regenerate all unlocked questions while preserving locked ones byte-for-byte, edit/delete, and export separate Question Paper and Answer Key PDFs via ReportLab.
- **Admin → AI & RAG Monitoring Dashboard:** Live DB metrics, NCERT Sources & Auto-Fetch table, Ingestion History, Vector DB verification, AI Connectivity (explicitly separating `NOT CONFIGURED`, `Mock Mode`, and `Live AI`), RAG Retrieval Trace Provenance Inspector, Retrieval/Scenario Evaluators, and Pytest Test Reports.

---

## 3. Technology Stack

- **Frontend:** React 18, Vite 6, Tailwind CSS v4 (`frontend/`)
- **Backend:** Python 3.13, FastAPI, SQLAlchemy + SQLite (`backend/`)
- **Document & Vector RAG:** PyMuPDF (`pymupdf`), Sentence-Transformers (`all-MiniLM-L6-v2`), ChromaDB
- **Math & Export:** SymPy, ReportLab
- **Testing & CI:** Pytest, FastAPI TestClient, Playwright (Chromium), GitHub Actions (`.github/workflows/ci.yml`)

---

## 4. Setup & Installation

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm

### 1. Configure Environment Variables
Copy `backend/.env.example` to `backend/.env` and configure server-side credentials:
```env
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash
GEMINI_API_KEY=your_server_side_api_key_here
AI_MOCK_MODE=false
```
*(Set `AI_MOCK_MODE=true` only for deterministic offline/CI testing without API keys.)*

### 2. Install Dependencies
```bash
pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
```

### 3. Run NCERT Auto-Fetch & Ingestion (All 14 Chapters)
Official NCERT source portal: [https://ncert.nic.in/textbook.php](https://ncert.nic.in/textbook.php). Downloaded PDFs are stored privately under `backend/data/textbook/` and excluded from git via `.gitignore`.
```bash
python -c "import sys; sys.path.insert(0, 'backend'); from app.db import init_db, SessionLocal; from app.ingestion.ncert_auto_fetch import run_auto_fetch_and_ingest; init_db(); db = SessionLocal(); print(run_auto_fetch_and_ingest(db)); db.close()"
```

### 4. Start Backend & Frontend
Terminal 1 (Backend API):
```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Terminal 2 (Frontend UI):
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 5. Running Tests & Evaluations

```bash
# Run full backend + API + Playwright E2E suite
python -m pytest backend/tests -v

# Run empirical retrieval, copy-check, RAG scenarios, and leak-test benchmarks
python backend/eval/run_full_suite_metrics.py
```

---

## 6. Measured Evaluation Summary

| Evaluation | Measured Outcome | Report |
|---|---|---|
| **Retrieval (15 Gold Queries)** | Setting A (300/50): **93.3% Recall@5**, **MRR 0.7000**, **100% chapter filtering** | [RETRIEVAL.md](RETRIEVAL.md) |
| **Copy Detection (20 Pairs)** | **9/10 copies caught**, **0/10 false positives** | [COPY_CHECK.md](COPY_CHECK.md) |
| **10 Grounded RAG Scenarios** | **10/10 passed** | [RAG_EVALUATION.md](RAG_EVALUATION.md) |
| **Model Leak & Prompt Injection** | **12/12 API/PDF checks passed**, 0 leaked terms | [LEAK_TEST.md](LEAK_TEST.md) |
| **Automated Pytest + Playwright** | **13/13 tests passed** in 106.65s | [TEST_REPORT.md](TEST_REPORT.md) |
| **CBSE 80m Paper Audit (Mock Mode)** | 38 Qs, 80/80 marks verified (`GEMINI_API_KEY` needed for live AI audit) | [AUDIT.md](AUDIT.md) |

---

## 7. Known Limitations

1. **Live LLM Credentials:** `backend/.env` is unconfigured by default, so live LLM paper generation and the live-AI `AUDIT.md` comparison require adding a valid `GEMINI_API_KEY` (or OpenAI/Groq/Anthropic key) to `backend/.env`.
2. **Stacked PDF Fractions:** NCERT PDFs render some stacked vertical fractions using line drawings and Symbol-font glyphs (e.g., `3/2` extracting as `3 2` in AP Example 1), which occasionally requires teacher review on fractional examples.
3. **Prose Word-Problem Verification:** SymPy verifies explicit equations, discriminants, AP sequences, and BPT/similarity ratios directly; qualitative geometry proofs and narrative word problems without explicit formulas are honestly flagged (`needs_review`) for teacher verification rather than blindly marked passed.
4. **Handwritten Dataset Photos:** `data/handwritten/HANDWRITTEN_QUESTIONS_GUIDE.md` contains the 15 prepared questions with registration number `12317053`; physical handwritten photographs (`quadratic_equations.jpg`, `arithmetic_progressions.jpg`, `triangles.jpg`) must be captured and placed in `data/handwritten/` before final submission.

---

## 8. AI Usage Declaration & Mistake Identified

- **AI Tools Used:** AI coding assistance was used to scaffold FastAPI routes, React components, test harnesses, and validation utilities, and server-side LLM adapters are integrated for question generation.
- **Example of an AI/Automated Mistake Identified & Fixed:**
  1. **SymPy Quadratic Coefficient Regex Bug:** During unit testing, `\b([a-zA-Z])\*\*2` failed to match `2x² - 4x + 3 = 0` because no word boundary `\b` exists between `2` and `x`, silently falling back to `"flagged"` (`symbolic_unparsed`). Caught by `test_sympy_math_verification` and fixed in `backend/app/validation/answer_check.py`.
  2. **Corrupt NCERT PDF Stream (`jemh110.pdf`):** Initial download produced a `zlib` header error returning 0 extracted characters for Chapter 10 while reporting 10 pages; detected via chunk-size verification and resolved by re-fetching `jemh110.pdf` (`14,115` chars, `21` chunks).

---

## 9. Cloud Deployment (Backend on Render + Frontend on Vercel / Render)

This repository includes ready-to-use deployment files (`render.yaml`, `backend/Dockerfile`, `frontend/vercel.json`, `frontend/.env.example`).

### Option A: One-Click Blueprint on Render (Backend + Frontend)
1. Push your repository to `https://github.com/Anshika7820/Vidhya-AI`.
2. In **Render Dashboard** $\to$ **New** $\to$ **Blueprint**, connect `Anshika7820/Vidhya-AI` (uses `render.yaml`).
3. When prompted for secret environment variables on `vidhya-ai-backend`, enter your `GEMINI_API_KEY`.
4. `AUTO_FETCH_ENABLED=true` automatically fetches and indexes all 14 NCERT chapters into the backend on startup.

### Option B: Separate Backend (Render) + Frontend (Vercel)
- **Backend (Render Web Service):**
  - Root Directory: `.`
  - Build Command: `pip install -r backend/requirements.txt`
  - Start Command: `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  - Env Vars: `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-2.5-flash`, `GEMINI_API_KEY=<your_key>`, `AI_MOCK_MODE=false`, `AUTO_FETCH_ENABLED=true`
- **Frontend (Vercel):**
  - Root Directory: `frontend`
  - Framework Preset: `Vite`
  - Build Command: `npm run build`, Output Directory: `dist`
  - Env Var: `VITE_API_BASE_URL=https://<your-render-backend>.onrender.com`
