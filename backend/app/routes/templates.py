"""Template listing and creation routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import TemplateCreate, TemplateOut
from app.services.template_service import create_template, list_templates

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.get("", response_model=list[TemplateOut])
def get_templates(db: Session = Depends(get_db)):
    return list_templates(db)


@router.post("", response_model=TemplateOut)
def post_template(payload: TemplateCreate, db: Session = Depends(get_db)):
    return create_template(db, payload)
