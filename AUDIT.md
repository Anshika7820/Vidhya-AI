# CBSE Board Paper Audit (`AUDIT.md`)

**Candidate:** Anshika (Registration No: `12317053`)  
**Assigned Focus Chapters:** Quadratic Equations, Arithmetic Progressions, Triangles  
**Template:** `cbse_board.json` (80 Marks, 38 Questions across Sections A–E)

---

## 1. Audit Context & Honesty Notice

- Live LLM credentials (`GEMINI_API_KEY`) were not configured in `backend/.env` during this build, so live LLM paper generation could not be executed here.
- An end-to-end 80-mark CBSE Board paper (`paper_id: ppr_b417a316cb`) was generated in explicit **Mock Mode** (`AI_MOCK_MODE=true`) and exported directly to `generated/question_paper.pdf` and `generated/answer_key.pdf` without manual edits.

---

## 2. Observed Paper & Validation Audit (`ppr_b417a316cb`, Mock Mode)

| Check / Metric | Observed Value | Notes |
|---|---|---|
| Total questions generated | **38** | Exact CBSE pattern: 18 MCQ + 2 A/R + 5 SA(2m) + 6 SA(3m) + 4 LA(5m) + 3 Case-Based(4m with 1+1+2) |
| Total marks verified | **80 / 80** | `marks_validated = true` enforced by `validate_paper_totals()` |
| Chapter restriction violations | **0** | All 38 questions sourced exclusively from Chapters 4, 5, and 6 |
| Fully approved slots | **6** | Distinct concepts + SymPy-verified answers + original stems + valid NCERT pages |
| Flagged (`needs_review`) slots | **4** | Qualitative/Assertion-Reason items honestly flagged `symbolic_unparsed` instead of falsely marked verified |
| Rejected slots caught by validation | **28** | Caught by `duplicate_concept_check` (cosine $\ge 0.78$) and `originality_check` (e.g. Triangles BPT stem matching NCERT Exercise 6.2 Q1) because Mock Mode uses deterministic template stems across 38 slots |
| Exported PDFs | **2 PDFs** | `generated/question_paper.pdf` & `generated/answer_key.pdf` (neutral metadata, zero model/provider names) |

### Before vs. After Validation Threshold & Normalization Fix (Pre-Audit vs. Post-Audit)
During system development, the two most common validation gaps we caught and fixed before generating the final artifacts were:
1. **Quadratic Coefficient SymPy Regex Bug:** Initially `verify_math_answer()` returned `flagged` (`symbolic_unparsed`) on equations with leading coefficients like `2x² - 4x + 3 = 0` because `\b([a-zA-Z])\*\*2` failed between `2` and `x`.
2. **Originality Math-Shorthand Normalization:** Initially 3/10 `COPY` pairs in `copy_pairs.csv` escaped detection (`7/10` caught) because symbols like `||`, `Δ`, `~` and raw numbers were not normalized prior to token Jaccard.

| Issue Measured | Before Fix | After Fix |
|---|---|---|
| `2x² - 4x + 3 = 0` discriminant verification | Failed to parse (`flagged`) | Independently verified (`passed`, $D = -8$) |
| Textbook copy pairs caught (`copy_pairs.csv`) | `7 / 10` | **`9 / 10`** (`0 / 10` false positives on `NEW`) |
| Mock-mode CBSE 80m duplicate/copy rejection | Not yet gated across 38 slots | **`28 / 38` repetitive slots explicitly caught & surfaced** |

*(To complete the live-LLM before/after audit on real 38-question AI outputs, set `GEMINI_API_KEY=<your_key>` and `AI_MOCK_MODE=false` in `backend/.env`, generate a live CBSE Board paper, inspect the flagged slots, tune prompts/slots, and regenerate.)*

---

## 3. Comparison With Handwritten Questions (`data/handwritten/HANDWRITTEN_QUESTIONS_GUIDE.md`)

Comparing the generated paper (`generated/question_paper.pdf`) against Anshika's 15 handwritten questions (Reg No: `12317053`):

### Two Examples Where the System Was Better
1. **Automated Root & Option Consistency Verification (Q1, Quadratic Equations, 1 Mark):**  
   In Q1 (`x² - 6x + 8 = 0`), the system automatically verified both roots (`2, 4`) via SymPy substitution, checked that the answer option `A` matches the roots, attached a structured marking scheme, and checked originality against all 22 extracted NCERT Chapter 4 questions in milliseconds—eliminating human arithmetic or distractor typos that can slip into manual papers.
2. **Enforced CBSE Case-Based Sub-Part Breakdown & Source Provenance (Section E, 4 Marks):**  
   The system guarantees exact `[1, 1, 2]` sub-question mark allocation and attaches the exact NCERT chapter, section, and printed page number alongside the retrieved passage excerpt (`RagTraceModel`) for auditability.

### Two Examples Where Handwritten Questions Were Better
1. **Real-World Speed/Distance Word Problem Framing (Handwritten Ch 4 Q5, 5 Marks):**  
   *Handwritten:* *"A cyclist covers a distance of 60 km at a uniform speed. Had the speed been 5 km/h faster, the journey would have taken 1 hour less. Find the original speed."*  
   **Why handwritten was better:** In Mock Mode, the system repeated a generic `"rectangular garden design uses the quadratic relation..."` stem with a pre-expanded equation (`x² - 6x + 8 = 0`), whereas the handwritten 5-mark problem tests authentic mathematical modeling (translating $\frac{60}{x} - \frac{60}{x+5} = 1$ into a quadratic equation) appropriate for a Board Long-Answer slot.
2. **Shadow-Similarity Contextual Application (Handwritten Ch 6 Q4, 3 Marks):**  
   *Handwritten:* *"A vertical pole of height 6 m casts a shadow 4 m long on the ground, and at the same time a nearby tower casts a shadow 28 m long. Find the height of the tower using triangle similarity."*  
   **Why handwritten was better:** The system's Mock Mode Triangles slots reused `"In triangle ABC, DE || BC with AD = ... Find EC"` (which our own originality checker rightly flagged as too close to NCERT Exercise 6.2 Q1), whereas the handwritten question applies AA similarity to a fresh physical measurement scenario.
