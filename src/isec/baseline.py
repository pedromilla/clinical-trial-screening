"""Keyword baseline ('regla simple de palabras clave') used only for comparison.

What an analyst would build without NLP: keyword presence plus a negation word earlier in the
same sentence. No numbers, no dates, no applicability rules. Not weakened on purpose (DEC-012).
"""
from __future__ import annotations

import re

from .config import Protocol
from .models import Outcome
from .text import normalize, sentences

EXCLUSION_KEYWORDS = ["insulina", "embarazo", "embarazada", "insuficiencia renal", "dialisis", "estudio"]
NEGATIONS = {"no", "sin", "niega"}
DM2_KEYWORDS = ["diabetes mellitus tipo 2", "diabetes tipo 2", "dm2"]
HBA1C_KEYWORDS = ["hba1c", "hemoglobina glicosilada"]


def _keyword_present(text: str, kw: str) -> bool:
    """True if kw appears in a sentence with no negation word before it."""
    for s in sentences(text):
        for m in re.finditer(rf"\b{re.escape(kw)}", s.norm):
            if not NEGATIONS & set(re.findall(r"[a-z]+", s.norm[: m.start()])):
                return True
    return False


def baseline_predict(text: str, protocol: Protocol | None = None) -> Outcome:
    """Exclusion keyword (not negated) → no_candidato; DM2 and HbA1c keywords → candidato; else revisar."""
    if any(_keyword_present(text, kw) for kw in EXCLUSION_KEYWORDS):
        return Outcome.NO_CANDIDATO
    norm = normalize(text)
    if any(k in norm for k in DM2_KEYWORDS) and any(k in norm for k in HBA1C_KEYWORDS):
        return Outcome.POSIBLE_CANDIDATO
    return Outcome.REVISAR
