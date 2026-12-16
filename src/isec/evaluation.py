"""Evaluation against labels: safety-first metrics, baseline comparison, per-criterion analysis.

Labels are read here only; nothing in this module feeds back into prediction.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support

from .config import Protocol
from .models import Assessment, Notice

CLASSES = ["posible_candidato", "revisar", "no_candidato"]
STATUSES = ["cumple", "no_cumple", "sin_informacion", "no_aplica"]


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """Wilson 95 % interval for k successes out of n."""
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def outcome_metrics(y_true: list[str], y_pred: list[str]) -> dict:
    """Safety metrics first, then standard classification metrics."""
    n = len(y_true)
    cand = [i for i, y in enumerate(y_true) if y == "posible_candidato"]
    false_discards = [i for i in cand if y_pred[i] == "no_candidato"]
    kept = len(cand) - len(false_discards)
    strict = sum(1 for i in cand if y_pred[i] == "posible_candidato")
    review = sum(1 for y in y_pred if y == "revisar")
    wrong_discards = sum(1 for t, p in zip(y_true, y_pred) if p == "no_candidato" and t != "no_candidato")
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=CLASSES, zero_division=0)
    return {
        "n": n,
        "candidates": len(cand),
        "false_discards_of_candidates": len(false_discards),
        "non_discard_recall": round(kept / len(cand), 3) if cand else None,
        "non_discard_recall_ci95": wilson(kept, len(cand)),
        "strict_candidate_recall": round(strict / len(cand), 3) if cand else None,
        "strict_candidate_recall_ci95": wilson(strict, len(cand)),
        "wrong_discards_total": wrong_discards,
        "review_rate": round(review / n, 3),
        "automatic_coverage": round(1 - review / n, 3),
        "accuracy": round(accuracy_score(y_true, y_pred), 3),
        "accuracy_ci95": wilson(sum(t == q for t, q in zip(y_true, y_pred)), n),
        "macro_f1": round(f1_score(y_true, y_pred, labels=CLASSES, average="macro", zero_division=0), 3),
        "per_class": {c: {"precision": round(p[i], 3), "recall": round(r[i], 3), "f1": round(f[i], 3), "support": int(s[i])}
                      for i, c in enumerate(CLASSES)},
        "confusion_matrix": {"labels": CLASSES, "rows_true_cols_pred": confusion_matrix(y_true, y_pred, labels=CLASSES).tolist()},
    }


def evaluate_all(assessments: list[Assessment], baseline: dict[str, str], labels: pd.DataFrame, protocol: Protocol) -> dict:
    """Compare system and baseline on the labeled notes; per-criterion agreement and error list."""
    out_map, st_map = protocol.label_mapping["outcome"], protocol.label_mapping["status"]
    by_id = {a.nota_id: a for a in assessments}
    lab = labels[labels.nota_id.isin(by_id)].copy()
    y_true = [out_map[v] for v in lab.resultado]
    y_sys = [by_id[i].outcome.value for i in lab.nota_id]
    y_base = [baseline[i] for i in lab.nota_id]

    per_criterion, errors = {}, []
    for c in protocol.criteria:
        exp = [st_map[v] for v in lab[c.label_column]]
        got = [next(r.status.value for r in by_id[i].criteria if r.criterion_id == c.id) if by_id[i].criteria else "sin_informacion"
               for i in lab.nota_id]
        cm = confusion_matrix(exp, got, labels=STATUSES).tolist()
        miss = [{"nota_id": i, "expected": e, "predicted": g} for i, e, g in zip(lab.nota_id, exp, got) if e != g]
        per_criterion[c.id] = {"label_column": c.label_column, "n": len(exp), "agreement": round(1 - len(miss) / len(exp), 3),
                               "mismatches": miss, "confusion": {"labels": STATUSES, "rows_true_cols_pred": cm}}
    for i, t, p in zip(lab.nota_id, y_true, y_sys):
        if t != p:
            a = by_id[i]
            diffs = [{"criterion_id": cid, **{k: m[k] for k in ("expected", "predicted")}}
                     for cid, v in per_criterion.items() for m in v["mismatches"] if m["nota_id"] == i]
            errors.append({"nota_id": i, "paciente_id": a.paciente_id, "expected": t, "predicted": p,
                           "criterion_differences": diffs, "flags": a.flags,
                           "severity": "critica" if t == "posible_candidato" and p == "no_candidato" else
                                       "alta" if p == "no_candidato" else "media"})
    quotes = [r for a in assessments if a.nota_id in set(lab.nota_id) for r in a.criteria if r.evidence_source == "text"]
    return {
        "test_set": {"n": len(lab), "note_ids": list(lab.nota_id)},
        "system": outcome_metrics(y_true, y_sys),
        "baseline": outcome_metrics(y_true, y_base),
        "per_criterion": per_criterion,
        "errors": errors,
        "baseline_errors": [{"nota_id": i, "expected": t, "predicted": p}
                            for i, t, p in zip(lab.nota_id, y_true, y_base) if t != p],
        "evidence": {"text_quotes": len(quotes), "valid": sum(r.evidence_valid for r in quotes),
                     "valid_rate": round(sum(r.evidence_valid for r in quotes) / len(quotes), 3) if quotes else None},
    }


def acceptance(assessments: list[Assessment], notices: list[Notice], evaluation: dict | None, privacy: dict,
               protocol: Protocol, examples_path: Path) -> dict:
    """CA1–CA7 computed from artifacts (CA7 is checked by a test against README)."""
    ex = json.loads(Path(examples_path).read_text(encoding="utf-8")) if Path(examples_path).exists() else {}
    by_id = {a.nota_id: a for a in assessments}
    st_map, out_map = protocol.label_mapping["status"], protocol.label_mapping["outcome"]

    def crit(nid: str, cid: str) -> str | None:
        a = by_id.get(nid)
        return next((r.status.value for r in a.criteria if r.criterion_id == cid), None) if a else None

    def check(key: str, cid: str, col: str) -> dict:
        spec = ex.get(key, {})
        nid, exp = spec.get("nota_id"), spec.get("esperado", {})
        if not nid or nid not in by_id:
            return {"ok": None, "detail": "nota no disponible"}
        ok = crit(nid, cid) == st_map[exp[col]] and by_id[nid].outcome.value == out_map[exp["resultado"]]
        return {"ok": ok, "detail": f"{nid}: {cid}={crit(nid, cid)}, resultado={by_id[nid].outcome.value}"}

    quotes = [r for a in assessments for r in a.criteria if r.evidence_source == "text"]
    literal_ok = all(r.evidence_valid for r in quotes)
    return {
        "CA1": {"ok": evaluation is not None and evaluation["system"]["false_discards_of_candidates"] == 0,
                "detail": f"candidatos etiquetados → no_candidato: {evaluation['system']['false_discards_of_candidates'] if evaluation else 'n/a'}"},
        "CA2": {"ok": privacy["total_leaks"] == 0, "detail": f"fugas detectadas: {privacy['total_leaks']} en {len(privacy['artifacts_scanned'])} artefactos"},
        "CA3": {"ok": literal_ok, "detail": f"citas literales válidas: {sum(r.evidence_valid for r in quotes)}/{len(quotes)}"},
        "CA4": check("CA4", "INC_HBA1C", "hba1c"),
        "CA5": check("CA5", "EXC_INSULIN", "insulina"),
        "CA6": {"ok": all(n.word_count <= int(protocol.notice["max_words"]) for n in notices) and
                all(n.paciente_id in n.text for n in notices),
                "detail": f"avisos: {len(notices)}, máx palabras: {max((n.word_count for n in notices), default=0)}"},
        "CA7": {"ok": None, "detail": "verificado por tests/test_acceptance.py::test_ca7_readme"},
    }
