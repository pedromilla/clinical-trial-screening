"""Copy the protected outputs the app reads into demo/ for the public Streamlit demo (DEC-025).

Every check runs before anything is written. The export is refused unless:
- the last run reported 0 leaks and persisted no original note (privacy_report.json);
- reports/junit.xml exists, is newer than the run and shows a full clean run: 0 failures, 0 errors, 0 skipped,
  with the CA1-CA7 acceptance tests executed (they are skipped when data/input/ is absent);
- no file to publish matches an email, phone or RUT pattern, a note-text field, a host name or a local path.
The test report is published without the machine's host name. Usage (after a full run):

    python -m isec run
    python -m pytest -q --junitxml=reports/junit.xml
    python scripts/export_demo.py
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from isec.privacy import pattern_hits  # noqa: E402

SOURCE = ROOT / "data" / "output"
TARGET = ROOT / "demo"
JUNIT = ROOT / "reports" / "junit.xml"
FILES = ["assessments.json", "notices.json", "evaluation.json", "privacy_report.json", "run_manifest.json"]
ACCEPTANCE = [f"test_ca{n}_" for n in range(1, 8)]
LOCAL = re.compile(r'hostname="[^"]+"|[A-Za-z]:[\\/]+Users|/home/')


class ExportRefused(Exception):
    """A check failed; nothing was written to demo/."""


def check_privacy(report: dict) -> None:
    if report["total_leaks"] or report["original_notes_found_in_outputs"]:
        raise ExportRefused("the last run reported leaks or persisted note text")


def check_report(xml: str) -> int:
    """Return the test count when the report is a full clean run with CA1-CA7 executed."""
    root = ET.fromstring(xml)
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    counts = {k: int(suite.get(k, "0")) for k in ("tests", "failures", "errors", "skipped")}
    if counts["failures"] or counts["errors"] or counts["skipped"]:
        raise ExportRefused(f"the test report is not a full clean run: {counts}")
    names = [case.get("name", "") for case in suite.iter("testcase")]
    missing = [p[5:-1].upper() for p in ACCEPTANCE if not any(n.startswith(p) for n in names)]
    if missing:
        raise ExportRefused(f"acceptance tests not executed: {', '.join(missing)}")
    return counts["tests"]


def check_publishable(name: str, text: str) -> None:
    hits = {k: v for k, v in pattern_hits(text).items() if v}
    if hits or LOCAL.search(text) or "protected_text" in text or '"texto"' in text:
        raise ExportRefused(f"{name} has personal-data patterns, note text or local identifiers")


def export(source: Path = SOURCE, target: Path = TARGET, junit: Path = JUNIT) -> dict:
    """Run every check, then write demo/. Raises ExportRefused (or FileNotFoundError) before any write."""
    privacy = json.loads((source / "privacy_report.json").read_text(encoding="utf-8"))
    check_privacy(privacy)
    if not junit.exists():
        raise ExportRefused(f"{junit.name} not found: run pytest with --junitxml first")
    if junit.stat().st_mtime < (source / "run_manifest.json").stat().st_mtime:
        raise ExportRefused("the test report is older than the last run: run pytest again")
    tests = check_report(junit.read_text(encoding="utf-8"))
    report = re.sub(r'hostname="[^"]*"', 'hostname=""', junit.read_text(encoding="utf-8")).encode("utf-8")
    staged = {name: (source / name).read_bytes() for name in FILES}
    for name, data in {**staged, "junit.xml": report}.items():
        check_publishable(name, data.decode("utf-8"))
    (target / "output").mkdir(parents=True, exist_ok=True)
    for name, data in staged.items():
        (target / "output" / name).write_bytes(data)
    (target / "junit.xml").write_bytes(report)
    run_id = json.loads(staged["run_manifest.json"])["run_id"]
    return {"run_id": run_id, "files": len(FILES), "tests": tests, "leaks": privacy["total_leaks"]}


def main() -> None:
    try:
        print(json.dumps(export()))
    except (ExportRefused, FileNotFoundError) as exc:
        sys.exit(f"export refused, demo/ unchanged: {exc}")


if __name__ == "__main__":
    main()
