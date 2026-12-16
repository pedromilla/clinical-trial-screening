"""Integration and acceptance tests (CA1–CA7) on the real package, run into a temporary folder."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from conftest import INPUT, ROOT, requires_package
from isec.privacy import redact
from isec.pipeline import run

pytestmark = [requires_package]


@pytest.fixture(scope="module")
def outputs(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    db = out / "audit.db"
    res = run(INPUT, ROOT / "config/protocols/EST-01.yaml", out, runtime_db=db)
    load = lambda n: json.loads((out / n).read_text(encoding="utf-8"))
    return {"dir": out, "db": db, "res": res, "assessments": load("assessments.json"), "notices": load("notices.json"),
            "evaluation": load("evaluation.json"), "acceptance": load("acceptance.json"), "privacy": load("privacy_report.json")}


@pytest.fixture(scope="module")
def originals():
    df = pd.read_csv(INPUT / "notas_clinicas.csv", encoding="utf-8", dtype=str)
    return dict(zip(df.nota_id, df.texto))


def _artifacts(outputs) -> list[str]:
    files = [p.read_text(encoding="utf-8") for p in outputs["dir"].glob("*.json")]
    files.append(outputs["db"].read_bytes().decode("utf-8", errors="ignore"))
    return files


@pytest.mark.integration
def test_pipeline_processes_whole_package(outputs):
    m = outputs["res"]["manifest"]
    assert m["notes_processed"] == 60 and m["schema_errors"] == []
    assert len(m["inputs_sha256"]) == 8 and m["protocol_sha256"]
    assert all(a["criteria"] and len(a["criteria"]) == 7 for a in outputs["assessments"])


@pytest.mark.integration
def test_pipeline_is_deterministic(outputs, tmp_path):
    again = run(INPUT, ROOT / "config/protocols/EST-01.yaml", tmp_path, runtime_db=tmp_path / "a.db", evaluate=False)
    second = json.loads((tmp_path / "assessments.json").read_text(encoding="utf-8"))
    assert [a["outcome"] for a in second] == [a["outcome"] for a in outputs["assessments"]]
    assert again["manifest"]["outcomes"] == outputs["res"]["manifest"]["outcomes"]


@pytest.mark.acceptance
def test_ca1_no_labeled_candidate_is_discarded(outputs):
    ev = outputs["evaluation"]["system"]
    assert ev["candidates"] == 10
    assert ev["false_discards_of_candidates"] == 0


@pytest.mark.acceptance
def test_ca2_every_quote_is_literal(outputs, originals):
    n = 0
    for a in outputs["assessments"]:
        for r in a["criteria"]:
            if r["evidence_source"] == "text":
                n += 1
                assert r["evidence_valid"] and r["evidence"] in originals[a["nota_id"]]
                for extra in r["additional_evidence"]:
                    assert extra in originals[a["nota_id"]]
    assert n > 0


@pytest.mark.acceptance
def test_ca3_no_personal_data_in_any_output(outputs, originals):
    secrets = set().union(*(redact(t).secrets for t in originals.values()))
    assert outputs["privacy"]["notes_with_pii"] == 10
    blobs = _artifacts(outputs)
    for s in secrets:
        assert not any(s in b for b in blobs)
    for b in blobs:
        assert not re.search(r"[\w.+\-]+@[\w\-]+\.\w+", b)
        assert not re.search(r"\+56\s?9", b)
    assert outputs["privacy"]["total_leaks"] == 0


@pytest.mark.acceptance
def test_ca3_original_text_is_not_persisted(outputs, originals):
    blobs = _artifacts(outputs)
    for text in originals.values():
        assert not any(text in b for b in blobs)


def _crit(outputs, nid, cid):
    a = next(x for x in outputs["assessments"] if x["nota_id"] == nid)
    return a, next(r for r in a["criteria"] if r["criterion_id"] == cid)


@pytest.mark.integration
def test_demo_snapshot_matches_pipeline_and_has_no_personal_data(outputs, originals):
    """The versioned demo snapshot equals a fresh run and carries no personal data or note text (DEC-025)."""
    demo = ROOT / "demo" / "output"
    snap = json.loads((demo / "assessments.json").read_text(encoding="utf-8"))
    key = lambda a: (a["nota_id"], a["outcome"], [(r["criterion_id"], r["status"], r["evidence"]) for r in a["criteria"]])
    assert [key(a) for a in snap] == [key(a) for a in outputs["assessments"]]
    assert json.loads((demo / "notices.json").read_text(encoding="utf-8")) == outputs["notices"]
    secrets = set().union(*(redact(t).secrets for t in originals.values()))
    blobs = [p.read_text(encoding="utf-8") for p in demo.glob("*.json")]
    assert not any(s in b for s in secrets for b in blobs)
    assert not any(text in b for text in originals.values() for b in blobs)


@pytest.mark.acceptance
def test_ca4_missing_hba1c_is_sin_informacion_and_revisar(outputs):
    ex = json.loads((INPUT / "ejemplos_aceptacion.json").read_text(encoding="utf-8"))["CA4"]
    a, r = _crit(outputs, ex["nota_id"], "INC_HBA1C")
    assert r["status"] == "sin_informacion" and a["outcome"] == "revisar"


@pytest.mark.acceptance
def test_ca5_insulin_use_is_exclusion_and_no_candidato(outputs):
    ex = json.loads((INPUT / "ejemplos_aceptacion.json").read_text(encoding="utf-8"))["CA5"]
    a, r = _crit(outputs, ex["nota_id"], "EXC_INSULIN")
    assert r["status"] == "cumple" and a["outcome"] == "no_candidato" and r["evidence_valid"]


@pytest.mark.acceptance
def test_ca6_notices_max_60_words_and_pac_only(outputs):
    assert outputs["notices"]
    for n in outputs["notices"]:
        assert n["word_count"] <= 60 and len(n["text"].split()) == n["word_count"]
        assert re.match(r"^PAC-\d{3}\b", n["text"]) and "NOTA-" not in n["text"]
        assert n["outcome"] in ("posible_candidato", "revisar")


@pytest.mark.acceptance
def test_ca7_readme_reports_metrics_baseline_and_three_errors(outputs):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    ev = outputs["evaluation"]
    assert re.search(r"baseline", readme, re.I)
    for i in (1, 2, 3):
        assert f"Error {i}" in readme
    for value in (ev["system"]["macro_f1"], ev["baseline"]["macro_f1"]):  # README is in Spanish: decimal comma
        assert f"{value:.2f}".replace(".", ",") in readme


@pytest.mark.acceptance
def test_e11_is_assigned_when_dm2_is_affirmed(outputs):
    for a in outputs["assessments"]:
        dx = next(r for r in a["criteria"] if r["criterion_id"] == "INC_DX")
        if dx["status"] == "cumple":
            assert a["icd10"] == "E11"


@pytest.mark.acceptance
def test_review_traceability_in_audit_log(outputs):
    from isec import audit
    events = audit.history(outputs["db"])
    assert len(events) == len(outputs["notices"]) and all(e["event"] == "notice_created" for e in events)
