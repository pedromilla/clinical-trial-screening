"""Copy the protected outputs the app reads into demo/ for the public Streamlit demo (DEC-025).

Refuses to export unless the last run reported 0 leaks and persisted no original note. The test report is copied
without the machine's host name. Usage (after a full run):

    python -m isec run
    python -m pytest -q --junitxml=reports/junit.xml
    python scripts/export_demo.py
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "output"
TARGET = ROOT / "demo"
FILES = ["assessments.json", "notices.json", "evaluation.json", "privacy_report.json", "run_manifest.json"]


def main() -> None:
    privacy = json.loads((SOURCE / "privacy_report.json").read_text(encoding="utf-8"))
    if privacy["total_leaks"] or privacy["original_notes_found_in_outputs"]:
        sys.exit("export refused: the last run reported leaks or persisted note text")
    (TARGET / "output").mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copyfile(SOURCE / name, TARGET / "output" / name)
    junit = ROOT / "reports" / "junit.xml"
    tests = None
    if junit.exists():
        xml = junit.read_text(encoding="utf-8")
        if re.search(r'(failures|errors)="[1-9]', xml):
            sys.exit("export refused: the test report has failures or errors")
        (TARGET / "junit.xml").write_bytes(re.sub(r'hostname="[^"]*"', 'hostname=""', xml).encode("utf-8"))
        tests = int(re.search(r'tests="(\d+)"', xml).group(1))
    manifest = json.loads((SOURCE / "run_manifest.json").read_text(encoding="utf-8"))
    print(json.dumps({"run_id": manifest["run_id"], "files": len(FILES), "tests": tests, "leaks": privacy["total_leaks"]}))


if __name__ == "__main__":
    main()
