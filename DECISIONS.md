# Engineering Decisions (`DECISIONS.md`)

**Candidate:** Anshika (Registration No: `12317053`)  
**Project:** NCERT Class 10 Mathematics RAG Question Paper Generator

---

## Decision 1: Chunking Strategy & Token Granularity

- **Options Considered:**
  1. Whole-chapter or whole-page raw text chunks.
  2. Fixed 500-token sliding window with 100-token overlap (Setting B).
  3. Structure-aware 300-token chunks with 50-token overlap (Setting A), split at section/example/exercise boundaries first.
- **Selected Option:** Structure-aware 300-token chunks with 50-token overlap (Setting A), with metadata `{chunk_id, chapter, section, page, kind}`.
- **Reasoning:** NCERT Mathematics chapters alternate rapidly between definitions, worked examples, and exercises on the same page. Keeping chunks bounded around 300 tokens inside `StructuredBlock` boundaries prevents worked examples from bleeding into exercise lists and improves precision when retrieving specific formulas or theorems.
- **Trade-offs / Limitations:** Multi-page proofs (such as Theorem 6.1 Basic Proportionality Theorem spanning pages 80–81) can split across two chunks, occasionally separating a theorem statement from its concluding steps.

---

## Decision 2: Dual Vector Collections & Multi-Signal Originality Detection

- **Options Considered:**
  1. Single ChromaDB collection holding both textbook explanations and textbook questions.
  2. LLM self-check asking the model whether its output copied NCERT.
  3. Separate ChromaDB collections (`ncert_knowledge_A` vs `ncert_textbook_questions`) plus a 4-signal deterministic detector in Python (`SequenceMatcher` normalized text similarity, stopword-filtered token Jaccard, mathematical structural skeleton similarity replacing numbers/variables with `<NUM>`/`<VAR>`, and local cosine embedding similarity).
- **Selected Option:** Dual collections + 4-signal Python originality engine (`copy_text_threshold=0.72`, `copy_structure_threshold=0.80`, `copy_embedding_threshold=0.82`).
- **Reasoning:** Asking an LLM if it copied a question is unreliable. Furthermore, number-swapped copies like `"Find the roots of 2x² - 5x + 3 = 0"` vs `"Find the roots of 3x² - 7x + 2 = 0"` have moderate string differences but **1.0 structural skeleton similarity**. Separating the don't-copy question bank also prevents exercise prompts from dominating RAG context over conceptual explanations.
- **Trade-offs / Limitations:** Very short, formulaic stems (`"Find the 10th term of the AP..."` vs `"Find the 14th term of the AP..."`) share nearly identical skeletons by nature, so thresholds must balance catching mechanical number-swaps against falsely blocking legitimate numerical short-answer items.

---

## Decision 3: Duplicate Concept Uniqueness ("One Fact, One Question")

- **Options Considered:**
  1. Rely solely on LLM-assigned `concept_id` uniqueness.
  2. Rely solely on pairwise embedding similarity across generated questions.
  3. Hybrid check combining normalized `concept_id` equality (`AP_NTH_TERM`) AND pairwise cosine similarity (`duplicate_concept_threshold=0.78`) against all accepted/locked questions in the paper.
- **Selected Option:** Hybrid `concept_id` + semantic similarity check (`backend/app/validation/concept_check.py`).
- **Reasoning:** LLMs sometimes assign different identifiers (`AP_10TH_TERM` vs `AP_GENERAL_TERM`) to questions testing the exact same mathematical fact. Pairwise embedding comparison catches semantic duplicates even when labels differ, and passes the used `concept_id` list back into subsequent slot prompts.
- **Trade-offs / Limitations:** Two questions with different scenario framing (e.g., seating rows vs weekly savings both using $S_n$) can have lower surface similarity while sharing an underlying formula; conversely, two distinct sub-topics using similar wording may occasionally approach the 0.78 threshold.

---

## Decision 4: Question Locking & Selective Regeneration

- **Options Considered:**
  1. Store generated paper as a single JSON blob and regenerate the entire paper, patching locked slots afterward.
  2. Relational SQLite schema (`Paper` -> `Question` -> `Answer`, `Validation`, `Lock`) where each slot owns an independent `question_id` and `LockModel` flag.
- **Selected Option:** Row-level relational persistence (`backend/app/services/question_service.py`) updating ONLY unlocked `QuestionModel` records in place.
- **Reasoning:** Updating only unlocked rows guarantees locked questions are never overwritten, deleted, or re-numbered. Locked questions are also pre-loaded into `accepted_context` before regenerating unlocked slots so new questions cannot duplicate a locked question's concept.
- **Trade-offs / Limitations:** Sequential slot regeneration ensures strong cross-slot concept deduplication, at the cost of linear latency when regenerating many unlocked slots at once.

---

## Decision 5: Independent Mathematical Verification with SymPy & Honest Flagging

- **Options Considered:**
  1. Trust the LLM's `correct_answer` and `solution_steps` without code verification.
  2. Attempt heuristic regex/LLM grading for all word problems and mark everything as passed.
  3. Deterministic SymPy + Python verification (`backend/app/validation/answer_check.py`) for parseable equations/sequences/ratios (root substitution, discriminant $b^2-4ac$, AP $a_n$ and $S_n$, BPT ratios, similar-triangle area ratios) combined with explicit `"flagged"` status when a prose word problem or geometric proof cannot be reliably parsed.
- **Selected Option:** SymPy symbolic verification with honest `"flagged"` fallback.
- **Reasoning:** Code must never pretend an unverified proof or complex word problem passed mathematical validation. Where equations or sequences are explicit, SymPy independently computes roots, discriminants, $a_n$, and $S_n$ and rejects mismatches; where natural-language geometry proofs occur, the system transparently flags them for teacher review.
- **Trade-offs / Limitations:** Complex multi-sentence word problems without an explicit printed equation are flagged (`needs_review`) rather than auto-verified unless the equation is stated in the prompt.

---

## Decision 6: Data-Driven Templates & Server-Only Model Security

- **Options Considered:**
  1. Hardcode CBSE 80-mark section logic inside Python loops and return raw provider errors to ease debugging.
  2. Store paper patterns as JSON files in `templates/` loaded into SQLite (`cbse_board.json`, `unit_test.json`, `practice_sheet.json`), plus strict server-side LLM configuration, prompt-injection filtering, output/error scrubbing, and neutral ReportLab PDF metadata.
- **Selected Option:** Data-driven JSON templates + strict server-side provider isolation (`backend/app/security.py`).
- **Reasoning:** New exam patterns can be added via JSON or `POST /api/templates` with zero code changes, while `validate_paper_totals()` independently verifies 80 marks and exact CBSE section counts. Isolating LLM credentials and model names server-side prevents disclosure across API errors, network responses, refine prompt injections, and exported PDF properties.
- **Trade-offs / Limitations:** Overly aggressive keyword blocking on refine instructions could reject a benign prompt that happens to mention a restricted brand term, though normal math/pedagogy instructions are unaffected.
