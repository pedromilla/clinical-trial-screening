"""Unit tests: text, temporal, privacy, engine, notices, audit."""
from __future__ import annotations

import ast
import logging
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from conftest import ROOT, make_note
from isec import audit
from isec.engine import decide
from isec.evidence import quote_is_valid
from isec.models import Assessment, CriterionResult, Outcome, Status
from isec.notices import build_notice, word_count
from isec.privacy import PiiLogFilter, contains_pii, detect_pii, redact
from isec.temporal import compare_to_threshold, find_dates, note_date
from isec.text import normalize, sentences

pytestmark = pytest.mark.unit


# ------------------------------------------------------------------ text/temporal
def test_normalize_keeps_offsets():
    s = "Función renal: VFG ≥ 30, señal año"
    assert len(normalize(s)) == len(s)
    assert normalize(s).startswith("funcion renal")


def test_sentences_do_not_split_decimals():
    parts = sentences("HbA1c 8.4 %, LDL 90. Sin insulina.")
    assert [p.text for p in parts] == ["HbA1c 8.4 %, LDL 90.", "Sin insulina."]


def test_month_year_is_an_interval():
    iv = find_dates("diagnosticada en diciembre de 2025", date(2026, 12, 2))[0]
    assert (iv.earliest, iv.latest, iv.granularity) == (date(2025, 12, 1), date(2025, 12, 31), "month")
    assert compare_to_threshold(iv, date(2025, 12, 16)) == "crosses"


def test_relative_expression_is_anchored_interval():
    iv = find_dates("dm2 de 3 anos de evolucion", date(2026, 12, 2))[0]
    assert iv.granularity == "relative" and iv.earliest < iv.latest <= date(2024, 6, 2)


def test_note_date():
    assert note_date(normalize("Control ambulatorio del 2 de diciembre de 2026.")) == date(2026, 12, 2)


# -------------------------------------------------------------------- privacy
@pytest.mark.parametrize("text,kind", [
    ("correo nombre.apellido@dominio-falso.cl.", "EMAIL"),
    ("teléfono +56 9 1234 5678.", "PHONE"),
    ("RUT 12.345.678-5", "RUT"),
    ("rut 7654321-K", "RUT"),
    ("Datos de contacto: Juana Pérez Rojas, teléfono", "NAME"),
], ids=["email", "phone", "rut_dotted", "rut_plain", "name_after_cue"])  # neutral ids: no PII in test reports
def test_detects_each_pii_type(text, kind):
    assert kind in {s.kind for s in detect_pii(text)}


def test_redaction_replaces_values_and_counts():
    red = redact("Datos de contacto: Juana Pérez Rojas, correo jp@falso-dominio.cl.")
    assert "Juana" not in red.protected_text and "jp@" not in red.protected_text
    assert red.counts == {"NAME": 1, "EMAIL": 1}
    assert "[NOMBRE]" in red.protected_text and "[CORREO]" in red.protected_text


def test_clinical_text_has_no_false_positive_pii():
    clinical = ("Control ambulatorio del 2 de diciembre de 2026. Paciente mujer de 45 años. Antecedentes: Diabetes "
                "mellitus tipo 2 diagnosticada en marzo de 2020. Exámenes recientes: HbA1c 8,4 %. Medicamentos: "
                "metformina 850 mg cada 12 horas, Lantus 10 UI. Test de embarazo negativo.")
    assert detect_pii(clinical) == []


def test_quote_validation_rejects_placeholders_and_non_literal():
    original = "No usa insulina. Datos de contacto: Juana Pérez Rojas."
    assert quote_is_valid("No usa insulina.", original)
    assert not quote_is_valid("No usa insulina", "otra nota")
    assert not quote_is_valid("Datos de contacto: [NOMBRE].", original)
    assert contains_pii("Datos de contacto: Juana Pérez Rojas.")


def test_log_filter_redacts(caplog):
    logger = logging.getLogger("isec.test")
    logger.addFilter(PiiLogFilter())
    with caplog.at_level(logging.INFO, logger="isec.test"):
        logger.info("contacto jp@falso-dominio.cl")
    assert "jp@" not in caplog.text


def test_no_network_imports_in_package_or_app():
    banned = {"requests", "httpx", "socket", "urllib.request", "http.client", "aiohttp"}
    for path in list((ROOT / "src").rglob("*.py")) + list((ROOT / "app").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not banned & set(names), f"{path.name} imports {names}"


def test_prediction_code_has_no_label_or_note_specific_logic():
    """Leakage guard: prediction modules never read labels nor mention specific note IDs."""
    import re
    # pipeline.py is excluded on purpose: it loads labels, but only for evaluation after every prediction is made.
    for name in ("extractors.py", "engine.py", "text.py", "temporal.py", "privacy.py", "evidence.py", "baseline.py",
                 "config.py", "notices.py", "models.py"):
        src = (ROOT / "src" / "isec" / name).read_text(encoding="utf-8")
        assert "etiquetas" not in src and not re.search(r"NOTA-\d{3}", src), name
    assert not re.search(r"NOTA-\d{3}", (ROOT / "config" / "protocols" / "EST-01.yaml").read_text(encoding="utf-8"))


# --------------------------------------------------------------------- engine
def _r(cid, ctype, status, valid=True, flags=()):
    return CriterionResult(criterion_id=cid, criterion_type=ctype, status=status, source_note_id="NOTA-900",
                           reason="t", evidence="x" if valid else None, evidence_valid=valid, flags=list(flags))


def _all_ok():
    return [_r("INC_AGE", "inclusion", Status.CUMPLE), _r("INC_DX", "inclusion", Status.CUMPLE),
            _r("INC_HBA1C", "inclusion", Status.CUMPLE), _r("EXC_PREG", "exclusion", Status.NO_APLICA),
            _r("EXC_RENAL", "exclusion", Status.NO_CUMPLE), _r("EXC_INSULIN", "exclusion", Status.NO_CUMPLE),
            _r("EXC_STUDY", "exclusion", Status.NO_CUMPLE)]


def test_engine_candidate(protocol):
    assert decide(_all_ok(), protocol).outcome == Outcome.POSIBLE_CANDIDATO


def test_engine_exclusion_present_discards(protocol):
    rs = _all_ok(); rs[5] = _r("EXC_INSULIN", "exclusion", Status.CUMPLE)
    d = decide(rs, protocol)
    assert d.outcome == Outcome.NO_CANDIDATO and d.failing == ["EXC_INSULIN"]


def test_engine_missing_info_goes_to_review_with_priority(protocol):
    rs = _all_ok(); rs[2] = _r("INC_HBA1C", "inclusion", Status.SIN_INFORMACION, valid=False)
    d = decide(rs, protocol)
    assert d.outcome == Outcome.REVISAR and d.review_priority == "alta"


def test_engine_never_discards_without_valid_evidence(protocol):
    rs = _all_ok(); rs[5] = _r("EXC_INSULIN", "exclusion", Status.CUMPLE, valid=False)
    assert decide(rs, protocol).outcome == Outcome.REVISAR


def test_engine_contradiction_is_not_a_discard(protocol):
    rs = _all_ok(); rs[0] = _r("INC_AGE", "inclusion", Status.NO_CUMPLE, flags=["contradiction"])
    assert decide(rs, protocol).outcome == Outcome.REVISAR


def test_engine_failing_wins_over_missing(protocol):
    rs = _all_ok(); rs[1] = _r("INC_DX", "inclusion", Status.NO_CUMPLE); rs[2] = _r("INC_HBA1C", "inclusion", Status.SIN_INFORMACION, valid=False)
    assert decide(rs, protocol).outcome == Outcome.NO_CANDIDATO


# -------------------------------------------------------------------- notices
def _assessment(outcome, criteria, pending=()):
    return Assessment(nota_id="NOTA-900", paciente_id="PAC-900", medico_id="MED-01", protocol_id="EST-01",
                      protocol_version="1.0.0", outcome=outcome, outcome_reason="t", icd10="E11",
                      criteria=criteria, pending=list(pending))


def test_notice_word_limit_worst_case(protocol):
    crit = [_r(c.id, c.type, Status.SIN_INFORMACION, valid=False) for c in protocol.criteria]
    n = build_notice(_assessment(Outcome.REVISAR, crit, [c.id for c in protocol.criteria]), protocol)
    assert n.word_count <= 60 and word_count(n.text) == n.word_count
    assert n.text.startswith("PAC-900") and "No contactar al paciente" in n.text


def test_no_notice_for_no_candidato(protocol):
    assert build_notice(_assessment(Outcome.NO_CANDIDATO, _all_ok()), protocol) is None


# ---------------------------------------------------------------------- audit
def test_audit_is_append_only_and_validates_ids(tmp_path):
    db = tmp_path / "a.db"
    kw = dict(nota_id="NOTA-900", paciente_id="PAC-900", medico_id="MED-01", protocol_version="1.0.0", proposed_outcome="revisar")
    assert audit.ensure_notice(db, run_id="r", **kw) is True
    assert audit.ensure_notice(db, run_id="r", **kw) is False
    audit.record(db, event="seen", **kw)
    audit.record(db, event="accepted", **kw)
    assert audit.current_status(db)["NOTA-900"] == "acepta evaluar"
    with pytest.raises(ValueError):
        audit.record(db, event="seen", **{**kw, "nota_id": "Juana Pérez"})
    with pytest.raises(ValueError):
        audit.record(db, event="discarded", reason_code="texto libre", **kw)
    con = sqlite3.connect(db)
    with pytest.raises(sqlite3.DatabaseError):
        con.execute("DELETE FROM events")
    con.close()


def test_objection_only_for_no_candidato_and_is_kept(tmp_path):
    db = tmp_path / "a.db"
    kw = dict(nota_id="NOTA-901", paciente_id="PAC-901", medico_id="MED-01", protocol_version="1.0.0")
    with pytest.raises(ValueError):
        audit.record(db, event="objected", proposed_outcome="revisar", **kw)
    audit.record(db, event="objected", proposed_outcome="no_candidato", **kw)
    assert audit.current_status(db)["NOTA-901"] == "objetado"
    assert set(audit.objections(db, "1.0.0")) == {"NOTA-901"}
    assert audit.objections(db, "2.0.0") == {}


def test_old_audit_db_is_migrated_without_losing_rows(tmp_path):
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, run_id TEXT,
          nota_id TEXT NOT NULL, paciente_id TEXT NOT NULL, medico_id TEXT NOT NULL, protocol_version TEXT NOT NULL,
          proposed_outcome TEXT NOT NULL,
          event TEXT NOT NULL CHECK (event IN ('notice_created','seen','accepted','discarded')),
          reason_code TEXT NOT NULL DEFAULT '');
        CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
        INSERT INTO events VALUES (7, '2026-12-16T00:00:00+00:00', 'r', 'NOTA-902', 'PAC-902', 'MED-01', '1.0.0',
          'revisar', 'notice_created', '');
        INSERT INTO events VALUES (9, '2026-12-16T00:01:00+00:00', NULL, 'NOTA-903', 'PAC-903', 'MED-01', '1.0.0',
          'no_candidato', 'seen', '');""")
    con.close()
    audit.record(db, event="objected", proposed_outcome="no_candidato", nota_id="NOTA-903", paciente_id="PAC-903",
                 medico_id="MED-01", protocol_version="1.0.0")
    rows = audit.history(db)
    assert [r["id"] for r in rows] == [10, 9, 7] and rows[0]["event"] == "objected"
    con = sqlite3.connect(db)
    assert con.execute("PRAGMA user_version").fetchone()[0] == 1
    for stmt in ("DELETE FROM events", "UPDATE events SET event='seen'"):
        with pytest.raises(sqlite3.DatabaseError):
            con.execute(stmt)
    con.close()


def test_schema_rejects_bad_ids():
    with pytest.raises(Exception):
        make_note("x").model_copy(update={}).__class__(nota_id="N1", paciente_id="PAC-1", tipo_identificador=7,
                                                        sexo_biologico_codigo=1, medico_id="MED-01", texto="x")


# ------------------------------------------------------------------ demo export (DEC-025)
def _export_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("export_demo", ROOT / "scripts" / "export_demo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _junit(skipped: int = 0, failures: int = 0, cases: range = range(1, 8)) -> str:
    names = "".join(f'<testcase name="test_ca{n}_case" />' for n in cases)
    return (f'<testsuites><testsuite errors="0" failures="{failures}" skipped="{skipped}" tests="9" '
            f'hostname="pc-local">{names}</testsuite></testsuites>')


def test_export_accepts_only_a_full_clean_test_run():
    ex = _export_module()
    assert ex.check_report(_junit()) == 9
    for bad in (_junit(skipped=13), _junit(failures=1), _junit(cases=range(1, 7))):
        with pytest.raises(ex.ExportRefused):
            ex.check_report(bad)


def test_export_refuses_personal_data_patterns_and_local_identifiers():
    ex = _export_module()
    ex.check_publishable("ok.json", '{"paciente_id": "PAC-301", "quote": "HbA1c 8,1 %"}')
    for bad in ('{"x": "persona.ficticia@correo-inventado.cl"}', '{"protected_text": ""}', 'hostname="pc-local"',
                '{"path": "C:/Users/someone/file"}'):
        with pytest.raises(ex.ExportRefused):
            ex.check_publishable("bad.json", bad)


def test_export_writes_nothing_when_a_check_fails(tmp_path):
    ex = _export_module()
    source, target, junit = tmp_path / "out", tmp_path / "demo", tmp_path / "junit.xml"
    source.mkdir()
    for name in ex.FILES:
        (source / name).write_text('{"run_id": "r"}', encoding="utf-8")
    (source / "privacy_report.json").write_text('{"total_leaks": 0, "original_notes_found_in_outputs": 0}',
                                                encoding="utf-8")
    with pytest.raises(ex.ExportRefused, match="not found"):
        ex.export(source, target, junit)
    junit.write_text(_junit(skipped=13), encoding="utf-8")
    with pytest.raises(ex.ExportRefused, match="full clean run"):
        ex.export(source, target, junit)
    junit.write_text(_junit(), encoding="utf-8")
    (source / "notices.json").write_text('{"x": "persona.ficticia@correo-inventado.cl"}', encoding="utf-8")
    with pytest.raises(ex.ExportRefused, match="notices.json"):
        ex.export(source, target, junit)
    assert not target.exists()
    (source / "notices.json").write_text("[]", encoding="utf-8")
    assert ex.export(source, target, junit)["tests"] == 9
    assert 'hostname=""' in (target / "junit.xml").read_text(encoding="utf-8")
    assert sorted(p.name for p in (target / "output").iterdir()) == sorted(ex.FILES)


# --------------------------------------------------------------------- app identity and wording (DEC-027)
def _palette() -> dict:
    """PALETTE literal from app/theme.py, read without importing streamlit."""
    tree = ast.parse((ROOT / "app" / "theme.py").read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "PALETTE")
    return ast.literal_eval(node.value)


@pytest.mark.unit
def test_streamlit_theme_matches_app_palette_and_fonts_are_served_locally():
    """config.toml and app/theme.py share the same colors; the font is self-hosted with its OFL license."""
    import tomllib
    cfg = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    pal = _palette()
    keys = {"primaryColor": "primary", "backgroundColor": "bg", "secondaryBackgroundColor": "bg2", "textColor": "text",
            "linkColor": "link", "borderColor": "border", "redColor": "red", "greenColor": "ok", "grayColor": "neutral"}
    for mode in ("light", "dark"):
        for key, token in keys.items():
            assert cfg["theme"][mode][key].lower() == pal[mode][token].lower(), (mode, key)
    assert cfg["server"]["enableStaticServing"] is True
    for face in cfg["theme"]["fontFaces"]:
        assert face["url"].startswith("app/static/") and not face["url"].startswith("http")
        assert (ROOT / face["url"]).stat().st_size > 100_000, face["url"]
    assert "SIL OPEN FONT LICENSE" in (ROOT / "app" / "static" / "fonts" / "OFL.txt").read_text(encoding="utf-8").upper()


@pytest.mark.unit
def test_app_text_avoids_authoritative_wording():
    """The UI never calls a result an eligibility verdict (clinical-safety rule)."""
    import re
    banned = re.compile(r"\bapto\b|elegible confirmad|validad[oa] cl[ií]nicamente", re.IGNORECASE)
    for src in (ROOT / "app").rglob("*.py"):
        assert not banned.search(src.read_text(encoding="utf-8")), src.name
