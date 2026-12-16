"""Synthetic adversarial cases (tests/fixtures/adversarial_cases.yaml) — not the original package."""
from __future__ import annotations

import pytest

from conftest import build_case_text, load_adversarial, status_of

SPEC, CASES = load_adversarial()

pytestmark = pytest.mark.adversarial


def test_base_note_is_candidate(assess):
    a, _ = assess(SPEC["base"], SPEC["base_sex"])
    assert a.outcome.value == SPEC["base_expect"]["outcome"]
    assert a.icd10 == "E11"


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_adversarial_case(case, assess):
    text = build_case_text(SPEC, case)
    a, secrets = assess(text, case.get("sex", SPEC["base_sex"]))
    for key, expected in case.get("expect", {}).items():
        got = a.outcome.value if key == "outcome" else status_of(a, key)
        assert got == expected, f"{case['id']} {key}: expected {expected}, got {got}"
    dumped = a.model_dump_json()
    for value in case.get("pii", []):
        assert value in secrets, f"{case['id']}: PII not detected"
        assert value not in dumped, f"{case['id']}: PII leaked into output"


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_every_quote_is_literal_and_pii_free(case, assess):
    text = build_case_text(SPEC, case)
    a, _ = assess(text, case.get("sex", SPEC["base_sex"]))
    for r in a.criteria:
        if r.evidence_source == "text":
            assert r.evidence_valid and r.evidence in text
            assert "[" not in r.evidence


def test_uncertainty_never_becomes_exclusion(assess):
    """Every case whose expected outcome is revisar must not be predicted no_candidato."""
    for case in CASES:
        if case.get("expect", {}).get("outcome") == "revisar":
            a, _ = assess(build_case_text(SPEC, case), case.get("sex", SPEC["base_sex"]))
            assert a.outcome.value != "no_candidato", case["id"]
