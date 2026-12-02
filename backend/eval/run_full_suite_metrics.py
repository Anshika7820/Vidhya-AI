"""Run full RAG evaluation (Recall@5, MRR, 10 scenarios), copy check, leak tests, and NCERT Auto-Fetch check."""

import json
import os
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db import SessionLocal, init_db  # noqa: E402
from app.export.pdf_generator import generate_paper_pdfs  # noqa: E402
from app.ingestion.ncert_auto_fetch import run_auto_fetch_and_ingest  # noqa: E402
from app.services.admin_service import (  # noqa: E402
    run_rag_scenarios,
    run_retrieval_evaluation,
    run_security_self_tests,
    run_validation_benchmark,
)
from app.services.ai_health_service import get_ai_health_summary  # noqa: E402
from app.services.question_service import create_paper_record, generate_full_paper  # noqa: E402
from app.services.template_service import get_template, seed_templates_from_disk  # noqa: E402
from eval.run_evaluations import eval_copy_pairs, eval_leak_tests  # noqa: E402


def main():
    init_db()
    db = SessionLocal()
    seed_templates_from_disk(db)

    print("1) Running NCERT Auto-Fetch (hash-diff check against ncert.nic.in)...")
    auto_fetch = run_auto_fetch_and_ingest(db, force_download=False, trigger_source="auto_fetch")
    print("   Auto-fetch:", {k: v for k, v in auto_fetch.items() if k != "chapters"})

    print("2) Running 15-query Retrieval Evaluation (Strategy A vs B: Recall@5, MRR)...")
    retrieval = run_retrieval_evaluation()
    print("   Strategy A:", {k: v for k, v in retrieval["strategy_A"].items() if k != "rows"})
    print("   Strategy B:", {k: v for k, v in retrieval["strategy_B"].items() if k != "rows"})

    print("3) Running 10 Grounded RAG Scenarios...")
    scenarios = run_rag_scenarios(db)
    print(f"   Scenarios passed: {scenarios['passed']}/{scenarios['total']}")

    print("4) Running 20-pair Copy Check & SymPy Benchmark...")
    copy_pairs = eval_copy_pairs()
    val_bench = run_validation_benchmark()
    print("   Copy check:", {k: v for k, v in copy_pairs.items() if k != "details"})

    print("5) Running 12 Leak Tests & Security Self-Tests...")
    leak_tests = eval_leak_tests()
    sec_tests = run_security_self_tests()
    print(f"   Leak tests passed: {sum(1 for t in leak_tests if t['passed'])}/{len(leak_tests)}")

    print("6) Checking AI Health (Live vs Mock)...")
    ai_health = get_ai_health_summary(db)
    print("   AI Health:", ai_health)

    print("7) Generating sample 80-mark CBSE Board paper in explicit MOCK MODE...")
    os.environ["AI_MOCK_MODE"] = "true"
    get_settings.cache_clear()
    paper_row = create_paper_record(
        db=db,
        template_id="cbse_board",
        selected_chapters=["Quadratic Equations", "Arithmetic Progressions", "Triangles"],
        difficulty="Medium",
        school_name="Vidhya Assessment Demo School",
        exam_name="CBSE Class 10 Mathematics Sample Board Paper",
    )
    paper_data = generate_full_paper(db, paper_row.paper_id)
    tpl = get_template(db, "cbse_board")
    qp_path, ak_path = generate_paper_pdfs(paper_data, tpl, REPO_ROOT / "generated")
    print(
        f"   CBSE Paper {paper_row.paper_id}: {len(paper_data['questions'])} questions, "
        f"{paper_data['total_marks']} marks, marks_validated={paper_data['marks_validated']}"
    )

    out_file = BACKEND_DIR / "eval" / "full_metrics.json"
    out_file.write_text(
        json.dumps(
            {
                "auto_fetch": auto_fetch,
                "retrieval": retrieval,
                "scenarios": scenarios,
                "copy_pairs": copy_pairs,
                "validation_benchmark": val_bench,
                "leak_tests": leak_tests,
                "security_self_tests": sec_tests,
                "ai_health_before_mock": ai_health,
                "sample_cbse_paper": {
                    "paper_id": paper_row.paper_id,
                    "generation_mode": "mock",
                    "question_count": len(paper_data["questions"]),
                    "total_marks": paper_data["total_marks"],
                    "marks_validated": paper_data["marks_validated"],
                    "approved_count": sum(1 for q in paper_data["questions"] if q["validation"]["overall_status"] == "approved"),
                    "needs_review_count": sum(1 for q in paper_data["questions"] if q["validation"]["overall_status"] == "needs_review"),
                    "rejected_count": sum(1 for q in paper_data["questions"] if q["validation"]["overall_status"] == "rejected"),
                    "qp_pdf": str(qp_path.name),
                    "ak_pdf": str(ak_path.name),
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    db.close()
    print(f"Saved full metrics to {out_file}")


if __name__ == "__main__":
    main()
