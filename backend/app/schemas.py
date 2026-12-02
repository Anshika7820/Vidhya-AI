"""Pydantic schemas for public API request/response payloads.

Note: Never include AI provider or model identifiers in any schema.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class IngestionRunRequest(BaseModel):
    force: bool = False
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None
    strategy: str = "A"


class IngestionStatusResponse(BaseModel):
    documents_ingested: int
    documents_skipped: int
    total_chunks: int
    total_textbook_questions: int
    chapters: List[str]


class ChapterInfo(BaseModel):
    number: int
    code: str
    name: str
    ingested: bool
    chunk_count: int = 0
    textbook_question_count: int = 0


class TemplateSection(BaseModel):
    name: str
    title: str = ""
    marks_per_question: int
    question_types: Dict[str, int]
    sub_question_marks: Optional[List[int]] = None


class TemplateCreate(BaseModel):
    template_id: Optional[str] = None
    name: str
    description: str = ""
    total_marks: int
    time_allowed: str = "3 Hours"
    instructions: List[str] = Field(default_factory=list)
    sections: List[TemplateSection]
    configurable_question_count: bool = False
    default_distribution: Dict[str, int] = Field(default_factory=dict)


class TemplateOut(TemplateCreate):
    template_id: str


class PaperCreateRequest(BaseModel):
    template_id: str
    selected_chapters: List[str] = Field(..., min_length=1)
    difficulty: str = "Medium"
    school_name: str = ""
    exam_name: str = "Class 10 Mathematics Examination"
    distribution: Optional[Dict[str, int]] = None  # For configurable Practice Sheet


class MarkingStep(BaseModel):
    step: str
    marks: float


class SubQuestionOut(BaseModel):
    label: str
    prompt: str
    marks: int
    answer: str = ""


class ValidationOut(BaseModel):
    originality_check: str
    duplicate_concept_check: str
    chapter_check: str
    marks_check: str
    answer_check: str
    source_check: str
    overall_status: str
    details: Dict[str, Any] = Field(default_factory=dict)


class QuestionOut(BaseModel):
    question_id: str
    paper_id: str
    slot_id: str
    slot_order: int
    section: str
    question_type: str
    marks: int
    difficulty: str
    chapter: str
    section_ref: str
    source_page: int
    source_excerpt: str
    question_text: str
    options: List[str] = Field(default_factory=list)
    sub_questions: List[SubQuestionOut] = Field(default_factory=list)
    correct_answer: str
    solution_steps: List[str] = Field(default_factory=list)
    marking_scheme: List[MarkingStep] = Field(default_factory=list)
    concept_id: str
    status: str
    is_locked: bool
    validation: Optional[ValidationOut] = None


class PaperOut(BaseModel):
    paper_id: str
    school_name: str
    exam_name: str
    template_id: str
    template_name: str
    selected_chapters: List[str]
    difficulty: str
    total_marks: int
    marks_validated: bool
    status: str
    questions: List[QuestionOut] = Field(default_factory=list)


class LockRequest(BaseModel):
    is_locked: Optional[bool] = None


class RefineRequest(BaseModel):
    instruction: str = Field(..., min_length=2, max_length=500)


class QuestionEditRequest(BaseModel):
    question_text: Optional[str] = None
    options: Optional[List[str]] = None
    correct_answer: Optional[str] = None
    solution_steps: Optional[List[str]] = None
    marks: Optional[int] = None
