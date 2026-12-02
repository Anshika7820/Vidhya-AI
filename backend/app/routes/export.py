"""PDF export routes for Question Paper and separate Answer Key."""

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import PaperModel, get_db
from app.export.pdf_generator import generate_paper_pdfs
from app.services.question_service import serialize_paper
from app.services.template_service import get_template

router = APIRouter(prefix="/api/papers", tags=["export"])


@router.get("/{paper_id}/export")
def export_paper(
    paper_id: str,
    doc: str = Query("question_paper", pattern="^(question_paper|answer_key|both)$"),
    db: Session = Depends(get_db),
):
    paper = db.query(PaperModel).filter(PaperModel.paper_id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")

    tpl = get_template(db, paper.template_id) or {"name": paper.template_id, "total_marks": paper.total_marks, "sections": []}
    paper_dict = serialize_paper(db, paper)
    settings = get_settings()
    out_dir = Path(settings.generated_dir)

    qp_path, ak_path = generate_paper_pdfs(paper_dict, tpl, out_dir, filename_prefix=paper_id)

    if doc == "both":
        return {
            "paper_id": paper_id,
            "question_paper_url": f"/api/papers/{paper_id}/export?doc=question_paper",
            "answer_key_url": f"/api/papers/{paper_id}/export?doc=answer_key",
            "question_paper_file": str(qp_path.name),
            "answer_key_file": str(ak_path.name),
        }

    target = qp_path if doc == "question_paper" else ak_path
    return FileResponse(
        path=str(target),
        media_type="application/pdf",
        filename=target.name,
    )
