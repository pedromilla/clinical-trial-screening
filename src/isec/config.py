"""Protocol configuration loading and validation (thresholds live in YAML, not in code)."""
from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

DEFAULT_PROTOCOL = Path("config/protocols/EST-01.yaml")


class CriterionDef(BaseModel):
    """One criterion as declared in the protocol YAML (extra keys hold thresholds)."""

    model_config = ConfigDict(extra="allow")
    id: str
    type: str
    label_column: str
    display: str
    short: str

    @field_validator("type")
    @classmethod
    def _type_ok(cls, v: str) -> str:
        if v not in {"inclusion", "exclusion"}:
            raise ValueError(f"criterion type must be inclusion|exclusion, got {v}")
        return v

    def param(self, key: str) -> Any:
        """Return a threshold/parameter declared for this criterion."""
        extra = self.model_extra or {}
        if key not in extra:
            raise KeyError(f"{self.id}: missing parameter '{key}' in protocol")
        return extra[key]


class Protocol(BaseModel):
    """Validated protocol definition."""

    protocol_id: str
    version: str
    title: str
    source_document: str
    reference_date: date
    icd10: dict[str, str]
    criteria: list[CriterionDef]
    label_mapping: dict[str, dict[str, str]]
    notice: dict[str, Any]
    lexicon: dict[str, list[str]]
    assumptions: list[dict[str, str]] = []
    sha256: str = ""

    def criterion(self, criterion_id: str) -> CriterionDef:
        """Return the criterion definition by id."""
        for c in self.criteria:
            if c.id == criterion_id:
                return c
        raise KeyError(criterion_id)

    def lex(self, key: str) -> list[str]:
        """Return a lexicon list, longest entries first (for greedy matching)."""
        return sorted(self.lexicon.get(key, []), key=len, reverse=True)


def load_protocol(path: Path | str = DEFAULT_PROTOCOL) -> Protocol:
    """Load and validate a protocol YAML, attaching its SHA-256 for traceability."""
    raw = Path(path).read_bytes()
    data = yaml.safe_load(raw.decode("utf-8"))
    proto = Protocol(**data)
    ids = [c.id for c in proto.criteria]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate criterion ids in protocol")
    proto.sha256 = hashlib.sha256(raw).hexdigest()
    return proto
