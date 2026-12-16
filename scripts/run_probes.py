"""Run the synthetic out-of-vocabulary probes and write a pass/fail report (aggregate, no real data).

Usage: python scripts/run_probes.py --label v1
       python scripts/run_probes.py --show O01   # one probe, criterion by criterion (for the demo)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from isec.config import Protocol, load_protocol  # noqa: E402
from isec.io import NoteRecord  # noqa: E402
from isec.pipeline import assess_note  # noqa: E402
from isec.privacy import redact  # noqa: E402


def build(spec: dict, case: dict) -> str:
    text = spec["base"]
    for old, new in case.get("replace", []):
        assert old in text, case["id"]
        text = text.replace(old, new)
    return " ".join([text, *case.get("append", [])])


def record(spec: dict, case: dict) -> NoteRecord:
    """Synthetic note record for one probe (fixed fictitious IDs)."""
    return NoteRecord(nota_id="NOTA-999", paciente_id="PAC-999", tipo_identificador=7,
                      sexo_biologico_codigo=case.get("sex", spec["base_sex"]), medico_id="MED-01", texto=build(spec, case))


def show(spec: dict, case: dict, protocol: Protocol) -> None:
    """Print one probe for a live demo: protected note, outcome and every criterion against the protocol."""
    rec = record(spec, case)
    a, _ = assess_note(rec, protocol)
    expect = case.get("expect", {})
    names = {c.id: c.display for c in protocol.criteria}
    print(f"Sonda {case['id']} (nota SINTÉTICA de prueba; no pertenece al paquete del desafío)")
    print(f"Nota (datos personales ocultos): {redact(rec.texto).protected_text}")
    exp_out = expect.get("outcome", "—")
    print(f"Resultado del asistente: {a.outcome.value} · esperado según el protocolo: {exp_out}")
    for r in a.criteria:
        exp = expect.get(r.criterion_id)
        mark = "✖" if exp and exp != r.status.value else "✔" if exp else "·"
        print(f"  {mark} {names[r.criterion_id]}: {r.status.value}" + (f" (esperado: {exp})" if exp else ""))
        print(f"      cita: {r.evidence or '—'}")
        print(f"      lectura del motor: {r.reason}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="v1")
    ap.add_argument("--show", metavar="ID", help="print one probe (e.g. O01) instead of writing the report")
    args = ap.parse_args()
    spec = yaml.safe_load((ROOT / "tests/fixtures/ood_probes.yaml").read_text(encoding="utf-8"))
    protocol = load_protocol(ROOT / "config/protocols/EST-01.yaml")
    if args.show:
        sys.stdout.reconfigure(encoding="utf-8")  # accents and ✔/✖ also when the output is piped
        case = next((c for c in spec["probes"] if c["id"] == args.show), None)
        if case is None:
            ap.error(f"unknown probe {args.show}")
        show(spec, case, protocol)
        return
    rows = []
    for case in spec["probes"]:
        a, secrets = assess_note(record(spec, case), protocol)
        got = {"outcome": a.outcome.value, **{r.criterion_id: r.status.value for r in a.criteria}}
        checks = {k: {"expected": v, "got": got[k], "ok": got[k] == v} for k, v in case.get("expect", {}).items()}
        dumped = a.model_dump_json()
        pii = [{"detected": v in " ".join(secrets), "leaked_in_assessment": v in dumped} for v in case.get("pii", [])]
        ok = all(c["ok"] for c in checks.values()) and all(p["detected"] and not p["leaked_in_assessment"] for p in pii)
        rows.append({"id": case["id"], "harm": case["harm"], "ok": ok, "checks": checks, "pii": pii})
    out = ROOT / "reports" / f"ood_probes_{args.label}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    fails = [r["id"] for r in rows if not r["ok"]]
    print(json.dumps({"label": args.label, "probes": len(rows), "passed": len(rows) - len(fails), "failed": fails}))


if __name__ == "__main__":
    main()
