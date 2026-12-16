"""Batch orchestration: ingest → redact → extract → validate → decide → notify → audit → evaluate."""
from __future__ import annotations

import json
import logging
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import audit
from .baseline import baseline_predict
from .config import DEFAULT_PROTOCOL, Protocol, load_protocol
from .engine import decide
from .evidence import validate
from .extractors import NoteContext, extract_all
from .io import NoteRecord, input_manifest, load_labels, load_notes
from .models import Assessment, Outcome, Status
from .notices import build_notice
from .privacy import PiiLogFilter, redact, scan_for_leaks

log = logging.getLogger("isec")


def setup_logging(log_dir: Path = Path("logs")) -> None:
    """File + console logging with the PII filter attached to every handler."""
    log_dir.mkdir(parents=True, exist_ok=True)
    if log.handlers:
        return
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for h in (logging.FileHandler(log_dir / "isec.log", encoding="utf-8"), logging.StreamHandler()):
        h.setFormatter(fmt)
        h.addFilter(PiiLogFilter())
        log.addHandler(h)


def assess_note(rec: NoteRecord, protocol: Protocol) -> tuple[Assessment, set[str]]:
    """Assess one note. Returns the assessment and the in-memory PII values (for leak checks only)."""
    red = redact(rec.texto)
    ctx = NoteContext(nota_id=rec.nota_id, text=red.protected_text, sex_code=rec.sexo_biologico_codigo, protocol=protocol)
    results, dm2 = extract_all(ctx)
    results = [validate(r, rec.texto) for r in results]
    d = decide(results, protocol)
    flags = sorted({f for r in results for f in r.flags})
    return Assessment(
        nota_id=rec.nota_id, paciente_id=rec.paciente_id, medico_id=rec.medico_id,
        protocol_id=protocol.protocol_id, protocol_version=protocol.version,
        outcome=d.outcome, outcome_reason=d.reason, icd10=protocol.icd10["code"] if dm2 else None,
        criteria=results, pending=d.pending, failing=d.failing, review_priority=d.review_priority,
        flags=flags, protected_text=red.protected_text, pii_redacted=red.counts,
    ), red.secrets


def _error_assessment(rec: NoteRecord, protocol: Protocol, err: Exception) -> Assessment:
    return Assessment(nota_id=rec.nota_id, paciente_id=rec.paciente_id, medico_id=rec.medico_id,
                      protocol_id=protocol.protocol_id, protocol_version=protocol.version, outcome=Outcome.REVISAR,
                      outcome_reason=f"Error de procesamiento ({type(err).__name__}): revisar manualmente",
                      criteria=[], flags=["processing_error"], review_priority="media")


def git_commit() -> str:
    """Current commit hash (traceability); 'unknown' outside git."""
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, timeout=10)
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "config"], capture_output=True, text=True, timeout=10).stdout
        return out.stdout.strip() + ("+dirty" if dirty.strip() else "")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def run(input_dir: Path = Path("data/input"), protocol_path: Path = DEFAULT_PROTOCOL,
        output_dir: Path = Path("data/output"), runtime_db: Path = audit.DEFAULT_DB,
        evaluate: bool = True, subset: str = "all") -> dict:
    """Process the package and write protected outputs. `subset`: all | dev (unlabeled notes only)."""
    setup_logging()
    t0 = time.perf_counter()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    protocol = load_protocol(protocol_path)
    notes, schema_errors = load_notes(input_dir)
    labels = load_labels(input_dir)
    if subset == "dev" and labels is not None:
        labeled = set(labels.nota_id)
        notes = [n for n in notes if n.nota_id not in labeled]
    output_dir.mkdir(parents=True, exist_ok=True)
    log.info("run %s: %d notes, %d schema errors, protocol %s v%s", run_id, len(notes), len(schema_errors),
             protocol.protocol_id, protocol.version)

    assessments, notices, secrets, baseline = [], [], set(), {}
    for rec in notes:
        try:
            a, sec = assess_note(rec, protocol)
            secrets |= sec
        except (ValueError, KeyError, IndexError) as err:  # one bad note never stops the batch
            log.warning("note %s: processing error %s", rec.nota_id, type(err).__name__)
            a = _error_assessment(rec, protocol, err)
        assessments.append(a)
        baseline[rec.nota_id] = baseline_predict(a.protected_text or redact(rec.texto).protected_text, protocol).value
        n = build_notice(a, protocol)
        if n is not None:
            notices.append(n)
            audit.ensure_notice(runtime_db, run_id=run_id, protocol_version=protocol.version, nota_id=a.nota_id,
                                paciente_id=a.paciente_id, medico_id=a.medico_id, proposed_outcome=a.outcome.value)
        log.info("note %s %s outcome=%s pending=%d", a.nota_id, a.paciente_id, a.outcome.value, len(a.pending))
    elapsed = time.perf_counter() - t0
    originals = [n.texto for n in notes]
    del notes

    _write(output_dir / "assessments.json", [a.model_dump(mode="json") for a in assessments])
    _write(output_dir / "notices.json", [n.model_dump(mode="json") for n in notices])
    _write(output_dir / "baseline.json", baseline)

    evaluation = None
    if evaluate and labels is not None:
        from .evaluation import evaluate_all
        evaluation = evaluate_all(assessments, baseline, labels, protocol)
        _write(output_dir / "evaluation.json", evaluation)

    manifest = {
        "run_id": run_id, "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit(), "protocol_id": protocol.protocol_id, "protocol_version": protocol.version,
        "protocol_sha256": protocol.sha256, "reference_date": protocol.reference_date.isoformat(),
        "inputs_sha256": input_manifest(input_dir), "subset": subset, "notes_processed": len(assessments),
        "schema_errors": schema_errors, "processing_seconds": round(elapsed, 3),
        "outcomes": {o.value: sum(a.outcome == o for a in assessments) for o in Outcome},
        "notices": len(notices), "evaluated": evaluation is not None,
    }
    _write(output_dir / "run_manifest.json", manifest)

    privacy = privacy_report(assessments, secrets, output_dir, runtime_db, originals)
    del originals  # original text is not kept beyond this point
    _write(output_dir / "privacy_report.json", privacy)
    from .evaluation import acceptance
    _write(output_dir / "acceptance.json",
           acceptance(assessments, notices, evaluation, privacy, protocol, input_dir / "ejemplos_aceptacion.json"))
    log.info("run %s done in %.2fs; leaks=%d", run_id, elapsed, privacy["total_leaks"])
    return {"manifest": manifest, "evaluation": evaluation, "privacy": privacy}


def privacy_report(assessments: list[Assessment], secrets: set[str], output_dir: Path, runtime_db: Path,
                   originals: list[str]) -> dict:
    """Aggregate privacy indicators + leak scan over every persisted artifact (counts only)."""
    blobs = [(p.name, p.read_text(encoding="utf-8")) for p in sorted(output_dir.glob("*.json")) if p.name != "privacy_report.json"]
    if runtime_db.exists():
        blobs.append((runtime_db.name, json.dumps(audit.history(runtime_db), ensure_ascii=False)))
    logf = Path("logs/isec.log")
    if logf.exists():
        blobs.append((logf.name, logf.read_text(encoding="utf-8")))
    scan = scan_for_leaks(blobs, secrets)
    total = sum(sum(v.values()) for v in scan.values())
    quotes = [(r.evidence, r.evidence_valid) for a in assessments for r in a.criteria if r.evidence_source == "text"]
    by_type: dict[str, int] = {}
    for a in assessments:
        for k, v in a.pii_redacted.items():
            by_type[k] = by_type.get(k, 0) + v
    return {
        "notes_evaluated": len(assessments),
        "notes_with_pii": sum(1 for a in assessments if a.pii_redacted),
        "entities_redacted_by_type": by_type,
        "text_quotes": len(quotes), "text_quotes_valid": sum(1 for _, v in quotes if v),
        "quotes_rejected": sum(1 for a in assessments for r in a.criteria if "evidence_rejected" in r.flags),
        "artifacts_scanned": [n for n, _ in blobs], "leak_scan": scan, "total_leaks": total,
        "original_notes_found_in_outputs": sum(1 for o in originals if any(o in c for _, c in blobs)),
    }
