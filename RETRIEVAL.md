# Retrieval Evaluation (`RETRIEVAL.md`)

**Candidate:** Anshika (Registration No: `12317053`)  
**Dataset:** `data/gold_queries.csv` (15 teacher-style queries across Chapters 4, 5, and 6)  
**Embedding Model:** `all-MiniLM-L6-v2` (384-dimensional normalized cosine embeddings in ChromaDB)

---

## Chunking Configurations Compared

| Setting | Chunk Size | Overlap | Collection | Recall@5 | Correct Page Rate | MRR | Chapter Filter Accuracy | Source Ref Completeness |
|---|---|---|---|---|---|---|---|---|
| **Setting A (Selected)** | **300 tokens** | **50 tokens** | `ncert_knowledge_A` | **0.9333 (14/15)** | **93.3%** | **0.7000** | **100.0%** | **100.0%** |
| Setting B | 500 tokens | 100 tokens | `ncert_knowledge_B` | 0.9333 (14/15) | 93.3% | 0.6856 | 100.0% | 100.0% |

**Empty-context refusal check:** Querying with `selected_chapters=[]` returned `0` chunks (`empty_context_handled = true`), and the validation engine rejects slots with empty retrieved context (`"Unable to generate a supported question for this slot from the selected chapters."`).

---

## Per-Query Results (Top-5 Retrieval)

| # | Chapter | Query | Target Page | Setting A (300/50) | Top-5 Pages (A) | RR (A) | Setting B (500/100) | Top-5 Pages (B) |
|---|---|---|---|---|---|---|---|---|
| 1 | Quadratic Equations | Find standard form of a quadratic equation ax^2 + bx + c = 0 | 39 | **Pass** | [47, 39, 44, 45, 45] | 0.500 | **Pass** | [47, 39, 44, 45, 45] |
| 2 | Quadratic Equations | Solve quadratic equation by factorisation splitting middle term | 42 | **Pass** | [42, 47, 43, 43, 41] | 1.000 | **Pass** | [42, 47, 43, 43, 41] |
| 3 | Quadratic Equations | Find discriminant b^2 - 4ac of a quadratic equation | 45 | **Pass** | [44, 46, 45, 45, 47] | 0.333 | **Pass** | [44, 46, 45, 45, 47] |
| 4 | Quadratic Equations | Determine nature of roots distinct equal or no real roots | 45 | **Pass** | [45, 44, 46, 45, 47] | 1.000 | **Pass** | [45, 44, 46, 45, 47] |
| 5 | Quadratic Equations | Consecutive positive integers sum of squares quadratic word problem | 44 | **Pass** | [44, 42, 40, 47, 39] | 1.000 | **Pass** | [44, 42, 40, 47, 39] |
| 6 | Arithmetic Progressions | Find first term a and common difference d of an arithmetic progression | 54 | **Pass** | [54, 57, 72, 52, 53] | 1.000 | **Pass** | [54, 72, 54, 61, 59] |
| 7 | Arithmetic Progressions | Check whether a list of numbers forms an AP | 54 | **Pass** | [53, 54, 54, 59, 55] | 0.500 | **Pass** | [53, 53, 59, 55, 54] |
| 8 | Arithmetic Progressions | Find the nth term of an AP using a + (n - 1)d | 58 | **Pass** | [57, 59, 58, 65, 58] | 0.333 | **Pass** | [59, 58, 65, 58, 54] |
| 9 | Arithmetic Progressions | Find how many two-digit numbers are divisible by 3 using AP | 59 | **Pass** | [59, 55, 58, 58, 62] | 1.000 | **Pass** | [59, 55, 58, 58, 59] |
| 10 | Arithmetic Progressions | Calculate sum of first n terms of an AP using S_n formula | 65 | **Pass** | [65, 69, 66, 65, 64] | 1.000 | **Pass** | [65, 69, 66, 65, 64] |
| 11 | Triangles | Conditions for similarity of two polygons corresponding angles and sides | 78 | **Pass** | [78, 77, 97, 89, 78] | 1.000 | **Pass** | [78, 77, 97, 89, 78] |
| 12 | Triangles | Basic Proportionality Theorem line parallel to one side of a triangle | 80 | **Pass** | [82, 80, 79, 81, 82] | 0.500 | **Pass** | [82, 80, 79, 82, 90] |
| 13 | Triangles | Converse of Basic Proportionality Theorem line dividing sides in same ratio | 82 | **Pass** | [82, 97, 81, 88, 79] | 1.000 | **Pass** | [82, 97, 88, 79, 80] |
| 14 | Triangles | AAA and AA criterion for similarity of two triangles | 88 | **Fail** | [90, 90, 85, 92, 94] | 0.000 | **Fail** | [90, 85, 92, 94, 87] |
| 15 | Triangles | SAS similarity criterion two sides proportional and included angle equal | 90 | **Pass** | [98, 92, 90, 92, 85] | 0.333 | **Pass** | [98, 92, 92, 90, 85] |

---

## Analysis & Selected Strategy

- **Selected Setting:** **Setting A (300 tokens, 50 overlap)**.
- **Why Setting A won:** Both strategies achieved **93.3% Recall@5 (14/15)** and **100% chapter-filtering accuracy**, but Setting A achieved a higher **Mean Reciprocal Rank (MRR = 0.7000 vs 0.6856)** because smaller 300-token chunks isolate worked examples and theorem statements cleanly without mixing adjacent exercises (for example, query #7 ranked p.54 at rank 2 under Setting A vs rank 5 under Setting B).
- **Analysis of the 1 Failed Query (#14):** `"AAA and AA criterion for similarity of two triangles"` targeted p.88 (`Theorem 6.3` / AA corollary), but retrieved pages `[90, 90, 85, 92, 94]`. On page 85 (`6.4 Criteria for Similarity of Triangles` intro), page 90 (SAS theorem), and pages 92–94 (worked examples applying AA/SSS/SAS), the exact phrase `"similarity criterion"` appears densely, whereas page 88 uses `"Theorem 6.3"` and step-by-step angle equality proof lines (`∠A = ∠D, ∠B = ∠E`), pushing p.88 just outside top-5. Hybrid BM25 + dense retrieval (`P2`) would recover exact `"AA"` / `"Theorem 6.3"` matches directly.
