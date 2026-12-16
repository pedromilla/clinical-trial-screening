"""Shared fixtures. Synthetic notes only here; the real package is used by integration tests."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from isec.config import load_protocol
from isec.io import NoteRecord
from isec.pipeline import assess_note

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
INPUT = ROOT / "data" / "input"


@pytest.fixture(scope="session")
def protocol():
    return load_protocol(ROOT / "config" / "protocols" / "EST-01.yaml")


def make_note(text: str, sex: int = 1) -> NoteRecord:
    return NoteRecord(nota_id="NOTA-900", paciente_id="PAC-900", tipo_identificador=7,
                      sexo_biologico_codigo=sex, medico_id="MED-01", texto=text)


@pytest.fixture(scope="session")
def assess(protocol):
    def _assess(text: str, sex: int = 1):
        return assess_note(make_note(text, sex), protocol)
    return _assess


def load_adversarial() -> tuple[dict, list[dict]]:
    spec = yaml.safe_load((FIXTURES / "adversarial_cases.yaml").read_text(encoding="utf-8"))
    return spec, spec["cases"]


def build_case_text(spec: dict, case: dict) -> str:
    text = spec["base"]
    for old, new in case.get("replace", []):
        assert old in text, f"{case['id']}: '{old}' not in base"
        text = text.replace(old, new)
    for extra in case.get("append", []):
        text = f"{text} {extra}"
    return text


def status_of(assessment, cid: str) -> str:
    return next(r.status.value for r in assessment.criteria if r.criterion_id == cid)


requires_package = pytest.mark.skipif(not (INPUT / "notas_clinicas.csv").exists(),
                                      reason="data/input/ not present (original package is not versioned)")
