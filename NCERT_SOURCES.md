# NCERT Sources & Auto-Fetch Attribution (`NCERT_SOURCES.md`)

**Official Portal:** [https://ncert.nic.in/textbook.php](https://ncert.nic.in/textbook.php)  
**Subject:** Class X Mathematics (Book Code: `jemh1`, Rationalised Edition)

---

## Copyright & Academic Reference Notice

- All 14 chapter PDFs are sourced directly from the official NCERT website (`ncert.nic.in`).
- Per NCERT copyright terms, downloaded PDFs and bulk extracted textbook text are kept **private on server storage** (`backend/data/textbook/`, `backend/data/chunks/`, `backend/data/textbook_questions/`), are excluded from version control via `.gitignore`, and are never exposed as bulk downloads to teachers.
- The URL domain allowlist in `backend/app/ingestion/ncert_auto_fetch.py` restricts automated discovery and fetching strictly to `ncert.nic.in`.

---

## Verified 14-Chapter Ingestion Inventory

Verified on `2026-12-02` via both full ingestion (`run_ingestion`) and official portal auto-fetch hash verification (`history_id: ing_0ba6029d10`, `portal_reachable: true`, `chapters_checked: 14`, `chapters_skipped: 14`, `errors: []`).

| # | Code | Chapter Name | Official Source URL | Pages | SHA-256 Prefix | Strategy A Chunks | Protected NCERT Qs | Indexed |
|---|---|---|---|---|---|---|---|---|
| 1 | `jemh101` | Real Numbers | `https://ncert.nic.in/textbook/pdf/jemh101.pdf` | 9 | `bd6466e8e7d4` | 21 | 11 | Yes |
| 2 | `jemh102` | Polynomials | `https://ncert.nic.in/textbook/pdf/jemh102.pdf` | 14 | `f040ca888111` | 25 | 14 | Yes |
| 3 | `jemh103` | Pair of Linear Equations in Two Variables | `https://ncert.nic.in/textbook/pdf/jemh103.pdf` | 14 | `d04ef69d830a` | 30 | 25 | Yes |
| 4 | `jemh104` | Quadratic Equations | `https://ncert.nic.in/textbook/pdf/jemh104.pdf` | 11 | `9aca4b28ad57` | 23 | 22 | Yes |
| 5 | `jemh105` | Arithmetic Progressions | `https://ncert.nic.in/textbook/pdf/jemh105.pdf` | 24 | `1367857e5cd3` | 53 | 66 | Yes |
| 6 | `jemh106` | Triangles | `https://ncert.nic.in/textbook/pdf/jemh106.pdf` | 26 | `028a1243ccd0` | 47 | 37 | Yes |
| 7 | `jemh107` | Coordinate Geometry | `https://ncert.nic.in/textbook/pdf/jemh107.pdf` | 14 | `ca7a4c207122` | 30 | 24 | Yes |
| 8 | `jemh108` | Introduction to Trigonometry | `https://ncert.nic.in/textbook/pdf/jemh108.pdf` | 20 | `5a4033fd2ab3` | 43 | 31 | Yes |
| 9 | `jemh109` | Some Applications of Trigonometry | `https://ncert.nic.in/textbook/pdf/jemh109.pdf` | 11 | `89c6c125039b` | 21 | 19 | Yes |
| 10 | `jemh110` | Circles | `https://ncert.nic.in/textbook/pdf/jemh110.pdf` | 10 | `aef0ee7e58d4` | 21 | 7 | Yes |
| 11 | `jemh111` | Areas Related to Circles | `https://ncert.nic.in/textbook/pdf/jemh111.pdf` | 7 | `1c73d7750139` | 13 | 12 | Yes |
| 12 | `jemh112` | Surface Areas and Volumes | `https://ncert.nic.in/textbook/pdf/jemh112.pdf` | 10 | `5108400be07a` | 23 | 21 | Yes |
| 13 | `jemh113` | Statistics | `https://ncert.nic.in/textbook/pdf/jemh113.pdf` | 31 | `18815e1f62df` | 57 | 36 | Yes |
| 14 | `jemh114` | Probability | `https://ncert.nic.in/textbook/pdf/jemh114.pdf` | 16 | `d5f516dc7109` | 38 | 41 | Yes |
| **Total** | | **14 / 14 Chapters** | | **217** | | **462** | **366** | **14 / 14** |

*(Note: During initial ingestion, `jemh110.pdf` experienced a transport-layer `zlib` stream corruption returning 0 characters; re-fetching verified `1,366,412` bytes, `14,115` extracted characters, `21` chunks, and `7` protected textbook questions.)*
