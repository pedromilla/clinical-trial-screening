"""Quote validation: every text quote must be a literal substring of the ORIGINAL note and PII-free."""
from __future__ import annotations

from .models import CriterionResult, Status
from .privacy import contains_pii


def quote_is_valid(quote: str | None, original: str) -> bool:
    """Literal substring of the original note and free of PII or placeholders."""
    return bool(quote) and quote in original and not contains_pii(quote)


def validate(result: CriterionResult, original: str) -> CriterionResult:
    """Validate quotes; a definitive status without a valid quote is downgraded to sin_informacion."""
    if result.evidence_source == "structured_field":
        result.evidence_valid = True
        return result
    if result.evidence_source == "none" or result.evidence is None:
        result.evidence_valid = False
        return result
    result.additional_evidence = [q for q in result.additional_evidence if quote_is_valid(q, original)]
    if quote_is_valid(result.evidence, original):
        result.evidence_valid = True
        return result
    # Never reconstruct a redacted fragment: drop the quote and stop asserting the status.
    result.evidence = None
    result.evidence_start = result.evidence_end = None
    result.evidence_valid = False
    result.evidence_source = "none"
    result.flags = sorted(set(result.flags) | {"evidence_rejected"})
    if result.status in (Status.CUMPLE, Status.NO_CUMPLE, Status.NO_APLICA):
        result.status = Status.SIN_INFORMACION
        result.reason = "La evidencia no pudo verificarse de forma segura (cita rechazada)"
    return result
