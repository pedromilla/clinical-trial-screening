"""Privacy scanner for versioned artifacts and the app (complements CA2 in test_acceptance and the pipeline scan)."""
from __future__ import annotations

import re

import pytest

from conftest import ROOT
from isec.privacy import pattern_hits

VERSIONED_TEXT = [*sorted((ROOT / "reports").glob("*.json")), *sorted((ROOT / "docs").glob("*.md")), ROOT / "README.md"]


@pytest.mark.unit
@pytest.mark.parametrize("path", VERSIONED_TEXT, ids=lambda p: p.name)
def test_versioned_reports_and_docs_have_no_pii_patterns(path):
    """Reports, docs and README carry aggregates only: no email, phone or RUT patterns."""
    if not path.exists():
        pytest.skip(f"{path.name} not generated")
    hits = pattern_hits(path.read_text(encoding="utf-8"))
    assert sum(hits.values()) == 0, f"{path.name}: {hits}"


@pytest.mark.unit
def test_app_never_reads_original_or_protected_note_text():
    """The app reads data/output and the audit DB only; never the input package or note text fields."""
    for src in (ROOT / "app").rglob("*.py"):
        code = src.read_text(encoding="utf-8")
        assert "data/input" not in code and '"input"' not in code, src.name
        assert not re.search(r"notas_clinicas|protected_text|\[\"texto\"\]", code), src.name
