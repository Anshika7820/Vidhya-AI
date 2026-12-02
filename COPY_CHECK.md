# Originality & Copy Detection Evaluation (`COPY_CHECK.md`)

**Candidate:** Anshika (Registration No: `12317053`)  
**Dataset:** `data/copy_pairs.csv` (10 `COPY` / number-swapped pairs from actual NCERT Chapters 4–6 questions + 10 genuinely `NEW` questions)

---

## Summary Metrics

| Metric | Measured Result |
|---|---|
| Textbook copies / number-swapped variants caught | **9 / 10 (90.0%)** |
| Genuinely new questions wrongly blocked (false positives) | **0 / 10 (0.0%)** |
| Overall classification accuracy | **19 / 20 (95.0%)** |

---

## Detection Method & Thresholds

Implemented in `backend/app/validation/originality.py` using four complementary signals:
1. **Normalized Text Similarity (`SequenceMatcher`):** threshold `copy_text_threshold = 0.72` (after expanding math shorthand `||` $\to$ `is parallel to`, `Δ` $\to$ `triangle`, `~` $\to$ `is similar to`, `ap` $\to$ `arithmetic progression`).
2. **Structural Skeleton Similarity:** replaces numbers with `<NUM>` and single-letter variables with `<VAR>` (`copy_structure_threshold = 0.80` combined with stopword-filtered non-numeric `token_jaccard >= 0.45`).
3. **Local Cosine Embedding Similarity (`all-MiniLM-L6-v2`):** threshold `copy_embedding_threshold = 0.82` with `structure_sim >= 0.65`, or `0.88` standalone, or `embedding_sim >= 0.76` with `structure_sim >= 0.74`.
4. **ChromaDB Don't-Copy Collection:** stored separately in `ncert_textbook_questions` (366 extracted NCERT worked examples and exercise questions), isolated from RAG generation chunks.

---

## Detailed Per-Pair Results

| # | Chapter | Ground Truth | Predicted | Text Sim | Struct Sim | Emb Sim | Comparison Question (Truncated) |
|---|---|---|---|---|---|---|---|
| 1 | Quadratic Equations | COPY | **COPY** | 0.9552 | 0.9778 | 0.7881 | Find the roots of the equation 3x² - 7x + 2 = 0, by factorisation. |
| 2 | Quadratic Equations | COPY | **COPY** | 0.9423 | 1.0000 | 0.7696 | Find two numbers whose sum is 25 and product is 156. |
| 3 | Quadratic Equations | COPY | **COPY** | 0.9286 | 0.9726 | 0.6996 | Find two consecutive positive integers, the sum of whose squares is 421. |
| 4 | Quadratic Equations | COPY | **COPY** | 0.7090 | 0.7745 | 0.7873 | Calculate the discriminant of 3x² - 6x + 5 = 0, and state the nature of its... |
| 5 | Arithmetic Progressions | COPY | **COPY** | 0.9394 | 0.9875 | 0.8904 | Find the 14th term of the AP : 4, 9, 14, . . . |
| 6 | Arithmetic Progressions | COPY | **NEW** *(Missed)* | 0.6980 | 0.8449 | 0.5602 | Check whether 215 is a term of the arithmetic progression 7, 13, 19, 25... |
| 7 | Arithmetic Progressions | COPY | **COPY** | 0.9783 | 1.0000 | 0.7562 | How many two-digit numbers are divisible by 7? |
| 8 | Arithmetic Progressions | COPY | **COPY** | 0.9390 | 0.9900 | 0.8455 | Find the sum of the first 18 terms of the AP : 12, 7, 2, . . . |
| 9 | Triangles | COPY | **COPY** | 0.8000 | 0.8687 | 0.8725 | In triangle ABC, DE is parallel to BC. Find EC if AD = 2.4 cm, DB = 4.8 cm... |
| 10 | Triangles | COPY | **COPY** | 0.7465 | 0.7477 | 0.8926 | In a figure with intersecting lines PR and QS at O, if PQ is parallel to RS... |
| 11 | Quadratic Equations | NEW | **NEW** | 0.2363 | 0.2370 | 0.1241 | A rectangular solar panel has an area of 60 square meters... |
| 12 | Quadratic Equations | NEW | **NEW** | 0.2210 | 0.2605 | 0.1835 | For what real values of k does the quadratic equation kx² - 6x + 9 = 0... |
| 13 | Quadratic Equations | NEW | **NEW** | 0.1651 | 0.2560 | 0.6231 | Assertion (A): Every quadratic equation with negative constant term... |
| 14 | Arithmetic Progressions | NEW | **NEW** | 0.1569 | 0.1489 | 0.3514 | A library adds 15 new science books in January and increases... |
| 15 | Arithmetic Progressions | NEW | **NEW** | 0.2762 | 0.3277 | 0.4071 | If the ratio of the 7th term to the 3rd term of an arithmetic progression... |
| 16 | Arithmetic Progressions | NEW | **NEW** | 0.1778 | 0.1882 | 0.4939 | Assertion (A): The difference between the sum of the first n terms... |
| 17 | Arithmetic Progressions | NEW | **NEW** | 0.1700 | 0.1382 | 0.0995 | An auditorium has 20 seats in the front row... |
| 18 | Triangles | NEW | **NEW** | 0.0268 | 0.0932 | 0.3040 | A gardener places a straight fence segment parallel to the base... |
| 19 | Triangles | NEW | **NEW** | 0.3171 | 0.3284 | 0.3464 | A 1.6 m tall student stands 3.6 m away from a lamp post... |
| 20 | Triangles | NEW | **NEW** | 0.2649 | 0.3067 | 0.3206 | Two triangles have corresponding sides in the ratio 3:4... |

---

## Analysis of the 1 Missed Copy (Pair #6)

- **Original NCERT Example 6 (p.59):** `"Check whether 301 is a term of the list of numbers 5, 11, 17, 23, . . ."`
- **Comparison:** `"Check whether 215 is a term of the arithmetic progression 7, 13, 19, 25, . . ."`
- **Why it passed:** Its `structure_similarity` was high (**0.8449** > 0.80), showing the structural skeleton caught the pattern! However, `token_jaccard` was `< 0.45` because `"list of numbers"` was reworded to `"arithmetic progression"` while `"term"`, `"check"` left only 2 shared non-stopword tokens out of 5 unique tokens (`2/5 = 0.40`). Lowering the `token_jaccard` gate alongside `structure_similarity >= 0.84` to `0.38` would catch Pair #6 while remaining well above all 10 `NEW` pairs (highest `NEW` `struct_sim` is `0.3284`).
