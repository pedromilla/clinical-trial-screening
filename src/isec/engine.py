"""Deterministic decision engine. Pure function of criterion results and the protocol."""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import Protocol
from .models import CriterionResult, Outcome, Status


@dataclass
class Decision:
    """Engine output for one note."""

    outcome: Outcome
    reason: str
    failing: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    review_priority: str | None = None


def _is_failing(r: CriterionResult) -> bool:
    """Definitive, verified evidence against eligibility (never uncertainty)."""
    definitive = (r.criterion_type == "inclusion" and r.status == Status.NO_CUMPLE) or (
        r.criterion_type == "exclusion" and r.status == Status.CUMPLE)
    return definitive and r.evidence_valid and "contradiction" not in r.flags


def _is_pending(r: CriterionResult) -> bool:
    if r.status == Status.SIN_INFORMACION:
        return True
    # A definitive status that is not safely backed is treated as pending, never as failing.
    unsafe_fail = ((r.criterion_type == "inclusion" and r.status == Status.NO_CUMPLE)
                   or (r.criterion_type == "exclusion" and r.status == Status.CUMPLE)) and not _is_failing(r)
    return unsafe_fail


def decide(results: list[CriterionResult], protocol: Protocol) -> Decision:
    """Apply the protocol decision rule conservatively (uncertainty → revisar, never exclusion)."""
    short = {c.id: c.short for c in protocol.criteria}
    failing = [r.criterion_id for r in results if _is_failing(r)]
    pending = [r.criterion_id for r in results if _is_pending(r)]
    if failing:
        names = ", ".join(short[c] for c in failing)
        return Decision(Outcome.NO_CANDIDATO, f"Criterio no satisfecho con evidencia: {names}", failing, pending)
    if pending:
        contradictions = any("contradiction" in r.flags for r in results)
        if len(pending) == 1 and not contradictions:
            priority = "alta"
        elif len(pending) <= 2 or contradictions:
            priority = "media"
        else:
            priority = "baja"
        names = ", ".join(short[c] for c in pending)
        return Decision(Outcome.REVISAR, f"Falta información o hay ambigüedad en: {names}", failing, pending, priority)
    return Decision(Outcome.POSIBLE_CANDIDATO, "Inclusiones acreditadas y exclusiones descartadas con evidencia", failing, pending)
