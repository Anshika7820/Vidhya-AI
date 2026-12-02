"""Template management service loading JSON templates into SQLite and expanding slots."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import TemplateModel
from app.schemas import TemplateCreate


def seed_templates_from_disk(db: Session) -> None:
    settings = get_settings()
    tpl_dir = Path(settings.templates_dir)
    if not tpl_dir.exists():
        return

    for json_file in sorted(tpl_dir.glob("*.json")):
        data = json.loads(json_file.read_text(encoding="utf-8"))
        tpl_id = data.get("template_id") or json_file.stem
        existing = db.query(TemplateModel).filter(TemplateModel.template_id == tpl_id).first()
        if not existing:
            db.add(
                TemplateModel(
                    template_id=tpl_id,
                    name=data["name"],
                    description=data.get("description", ""),
                    total_marks=int(data["total_marks"]),
                    time_allowed=data.get("time_allowed", "3 Hours"),
                    instructions_json=json.dumps(data.get("instructions", [])),
                    sections_json=json.dumps(data.get("sections", [])),
                    configurable_question_count=bool(data.get("configurable_question_count", False)),
                    default_distribution_json=json.dumps(data.get("default_distribution", {})),
                )
            )
    db.commit()


def template_to_dict(row: TemplateModel) -> Dict[str, Any]:
    return {
        "template_id": row.template_id,
        "name": row.name,
        "description": row.description,
        "total_marks": row.total_marks,
        "time_allowed": row.time_allowed,
        "instructions": json.loads(row.instructions_json or "[]"),
        "sections": json.loads(row.sections_json or "[]"),
        "configurable_question_count": row.configurable_question_count,
        "default_distribution": json.loads(row.default_distribution_json or "{}"),
    }


def list_templates(db: Session) -> List[Dict[str, Any]]:
    rows = db.query(TemplateModel).all()
    return [template_to_dict(r) for r in rows]


def get_template(db: Session, template_id: str) -> Optional[Dict[str, Any]]:
    row = db.query(TemplateModel).filter(TemplateModel.template_id == template_id).first()
    return template_to_dict(row) if row else None


def create_template(db: Session, payload: TemplateCreate) -> Dict[str, Any]:
    tpl_id = payload.template_id or f"tpl_{uuid.uuid4().hex[:8]}"
    row = TemplateModel(
        template_id=tpl_id,
        name=payload.name,
        description=payload.description,
        total_marks=payload.total_marks,
        time_allowed=payload.time_allowed,
        instructions_json=json.dumps(payload.instructions),
        sections_json=json.dumps([s.model_dump() for s in payload.sections]),
        configurable_question_count=payload.configurable_question_count,
        default_distribution_json=json.dumps(payload.default_distribution),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return template_to_dict(row)


def expand_template_to_slots(
    template: Dict[str, Any],
    selected_chapters: List[str],
    difficulty: str,
    distribution_override: Optional[Dict[str, int]] = None,
) -> List[Dict[str, Any]]:
    """Expand a data-driven template into ordered individual question slots."""
    slots: List[Dict[str, Any]] = []
    order = 1

    for sec in template.get("sections", []):
        sec_name = sec["name"]
        marks = int(sec["marks_per_question"])
        sub_marks = sec.get("sub_question_marks")
        q_types = dict(sec.get("question_types", {}))

        if template.get("configurable_question_count") and distribution_override:
            q_types = {k: int(v) for k, v in distribution_override.items() if int(v) > 0}

        sec_counter = 1
        for q_type, count in q_types.items():
            for _ in range(int(count)):
                slots.append(
                    {
                        "slot_id": f"{sec_name}{sec_counter}",
                        "slot_order": order,
                        "section": sec_name,
                        "type": q_type,
                        "marks": marks,
                        "difficulty": difficulty,
                        "allowed_chapters": list(selected_chapters),
                        "sub_question_marks": sub_marks if q_type == "case_based" else None,
                    }
                )
                sec_counter += 1
                order += 1

    return slots
