"""Physician notices: PAC code only, ≤ max_words, never addressed to the patient."""
from __future__ import annotations

from .config import Protocol
from .models import Assessment, Notice, Outcome, Status

OUTCOME_LABEL = {Outcome.POSIBLE_CANDIDATO: "posible candidato", Outcome.REVISAR: "revisar", Outcome.NO_CANDIDATO: "no candidato"}


def word_count(text: str) -> int:
    """Words = whitespace-separated tokens (the rule used by the acceptance test)."""
    return len(text.split())


def _names(a: Assessment, protocol: Protocol, pred) -> list[str]:
    short = {c.id: c.short for c in protocol.criteria}
    return [short[r.criterion_id] for r in a.criteria if pred(r)]


def build_notice(a: Assessment, protocol: Protocol) -> Notice | None:
    """Build the notice for notifiable outcomes; returns None for no_candidato."""
    if a.outcome.value not in protocol.notice["notify_outcomes"]:
        return None
    max_words = int(protocol.notice["max_words"])
    met = _names(a, protocol, lambda r: r.criterion_type == "inclusion" and r.status == Status.CUMPLE)
    short = {c.id: c.short for c in protocol.criteria}
    excl_ok = [short[r.criterion_id] + (" (no aplica)" if r.status == Status.NO_APLICA else "") for r in a.criteria
               if r.criterion_type == "exclusion" and r.status in (Status.NO_CUMPLE, Status.NO_APLICA)]
    pending_names = _names(a, protocol, lambda r: r.criterion_id in a.pending)
    dx = " (E11)" if a.icd10 else ""
    head = f"{a.paciente_id} · {protocol.protocol_id}: preevaluación «{OUTCOME_LABEL[a.outcome]}»{dx}."
    tail = "Requiere revisión médica antes de decidir. No contactar al paciente."
    parts = [head,
             f"Cumple: {', '.join(met) or 'ninguna inclusión acreditada'}.",
             f"Exclusiones no detectadas: {', '.join(excl_ok) or 'ninguna'}.",
             f"Sin información: {', '.join(pending_names) or 'ninguno'}.",
             tail]
    text = " ".join(parts)
    if word_count(text) > max_words:  # compact form keeps pending items explicit
        text = " ".join([head, f"Inclusiones acreditadas: {len(met)}/3; exclusiones no detectadas: {len(excl_ok)}/4.",
                         f"Pendiente: {', '.join(pending_names) or 'ninguno'}.", tail])
    if word_count(text) > max_words:
        text = " ".join([head, f"Pendientes: {len(pending_names)}.", tail])
    return Notice(nota_id=a.nota_id, paciente_id=a.paciente_id, medico_id=a.medico_id, outcome=a.outcome,
                  text=text, word_count=word_count(text))
