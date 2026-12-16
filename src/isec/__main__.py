"""CLI: python -m isec run [--no-eval] [--subset dev|all]."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import run


def main() -> None:
    ap = argparse.ArgumentParser(prog="isec", description="Preevaluación EST-01 (datos ficticios)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="procesa el paquete y escribe data/output/")
    r.add_argument("--input", type=Path, default=Path("data/input"))
    r.add_argument("--protocol", type=Path, default=Path("config/protocols/EST-01.yaml"))
    r.add_argument("--output", type=Path, default=Path("data/output"))
    r.add_argument("--no-eval", action="store_true", help="no calcular métricas contra etiquetas")
    r.add_argument("--subset", choices=["all", "dev"], default="all", help="dev = solo notas sin etiqueta")
    args = ap.parse_args()
    res = run(args.input, args.protocol, args.output, evaluate=not args.no_eval, subset=args.subset)
    m = res["manifest"]
    summary = {"run_id": m["run_id"], "notes": m["notes_processed"], "outcomes": m["outcomes"], "notices": m["notices"],
               "leaks": res["privacy"]["total_leaks"], "seconds": m["processing_seconds"]}
    if res["evaluation"]:
        s = res["evaluation"]["system"]
        summary["eval"] = {k: s[k] for k in ("false_discards_of_candidates", "non_discard_recall", "accuracy", "macro_f1", "review_rate")}
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
