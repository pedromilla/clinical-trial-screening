"""Run the synthetic out-of-vocabulary probes and write a pass/fail report (aggregate, no real data).

Usage: python scripts/run_probes.py --label v1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from isec.config import load_protocol  # noqa: E402
from isec.io import NoteRecord  # noqa: E402
from isec.pipeline import assess_note  # noqa: E402


def build(spec: dict, case: dict) -> str:
    text = spec["base"]
    for old, new in case.get("replace", []):
        assert old in text, case["id"]
        text = text.replace(old, new)
    return " ".join([text, *case.get("append", [])])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="v1")
    args = ap.parse_args()
    spec = yaml.safe_load((ROOT / "tests/fixtures/ood_probes.yaml").read_text(encoding="utf-8"))
    protocol = load_protocol(ROOT / "config/protocols/EST-01.yaml")
    rows = []
    for case in spec["probes"]:
        rec = NoteRecord(nota_id="NOTA-999", paciente_id="PAC-999", tipo_identificador=7,
                         sexo_biologico_codigo=case.get("sex", spec["base_sex"]), medico_id="MED-01", texto=build(spec, case))
        a, secrets = assess_note(rec, protocol)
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
