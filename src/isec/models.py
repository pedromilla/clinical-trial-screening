"""Typed output models shared by the pipeline, the engine and the app."""
from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class Status(str, Enum):
    """Per-criterion status. For exclusions, CUMPLE means the exclusion is present."""

    CUMPLE = "cumple"
    NO_CUMPLE = "no_cumple"
    SIN_INFORMACION = "sin_informacion"
    NO_APLICA = "no_aplica"


class Outcome(str, Enum):
    """Final preliminary outcome produced by the decision engine."""

    POSIBLE_CANDIDATO = "posible_candidato"
    NO_CANDIDATO = "no_candidato"
    REVISAR = "revisar"


class CriterionResult(BaseModel):
    """Structured, verifiable result for one protocol criterion in one note."""

    criterion_id: str
    criterion_type: str  # inclusion | exclusion
    status: Status
    extracted_value: Optional[str] = None
    normalized_value: Optional[Any] = None
    unit: Optional[str] = None
    evidence: Optional[str] = None
    evidence_start: Optional[int] = None
    evidence_end: Optional[int] = None
    evidence_source: str = "text"  # text | structured_field | none
    evidence_valid: bool = False
    additional_evidence: list[str] = Field(default_factory=list)
    source_note_id: str
    reason: str
    flags: list[str] = Field(default_factory=list)


class Assessment(BaseModel):
    """Note-level preliminary assessment (no original text, no PII)."""

    nota_id: str
    paciente_id: str
    medico_id: str
    protocol_id: str
    protocol_version: str
    outcome: Outcome
    outcome_reason: str
    icd10: Optional[str] = None
    criteria: list[CriterionResult]
    pending: list[str] = Field(default_factory=list)
    failing: list[str] = Field(default_factory=list)
    review_priority: Optional[str] = None  # alta | media | baja (only for revisar)
    flags: list[str] = Field(default_factory=list)
    protected_text: str = Field(default="", exclude=True)  # in memory only (minimization, DEC-018)
    pii_redacted: dict[str, int] = Field(default_factory=dict)


class Notice(BaseModel):
    """Physician notice: PAC code only, at most N words."""

    nota_id: str
    paciente_id: str
    medico_id: str
    outcome: Outcome
    text: str
    word_count: int
