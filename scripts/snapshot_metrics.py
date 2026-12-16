"""Write an aggregate, commit-safe metrics snapshot (no note text) from data/output/.

Usage: python scripts/snapshot_metrics.py --label v1.1 [--output-dir data/output]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--label", required=True)
ap.add_argument("--output-dir", default="data/output")
ap.add_argument("--dest", default="reports")
a = ap.parse_args()
out = Path(a.output_dir)
ev = json.loads((out / "evaluation.json").read_text(encoding="utf-8"))
man = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
acc = json.loads((out / "acceptance.json").read_text(encoding="utf-8"))
priv = json.loads((out / "privacy_report.json").read_text(encoding="utf-8"))
snap = {
    "label": a.label,
    "run": {k: man[k] for k in ("run_id", "git_commit", "protocol_version", "protocol_sha256", "inputs_sha256", "outcomes",
                                "notes_processed", "processing_seconds")},
    "system": ev["system"], "baseline": ev["baseline"],
    "per_criterion_agreement": {k: v["agreement"] for k, v in ev["per_criterion"].items()},
    "per_criterion_confusion": {k: v["confusion"] for k, v in ev["per_criterion"].items()},
    "system_errors": ev["errors"], "baseline_errors": ev["baseline_errors"], "evidence": ev["evidence"],
    "acceptance": acc,
    "privacy": {k: priv.get(k) for k in ("notes_with_pii", "entities_redacted_by_type", "text_quotes", "text_quotes_valid",
                                          "total_leaks", "original_notes_found_in_outputs")},
}
dest = Path(a.dest) / f"metrics_{a.label}.json"
dest.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"written": str(dest), "commit": man["git_commit"]}))
