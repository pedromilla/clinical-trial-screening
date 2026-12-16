"""Append-only local audit log (SQLite). Stores IDs, outcomes and actions — never note text."""
from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path("data/runtime/audit.db")
EVENTS = {"notice_created", "seen", "accepted", "discarded"}
ACTION_LABEL = {"notice_created": "pendiente", "seen": "visto", "accepted": "acepta evaluar", "discarded": "descartado"}
REASONS = {
    "": "",
    "criterio_no_cumplido_al_revisar": "Al revisar la ficha no cumple un criterio",
    "dato_actualizado": "Hay información clínica más reciente",
    "contraindicacion_clinica": "Juicio clínico del médico tratante",
    "otro": "Otro motivo (sin texto libre)",
}
_ID = {"nota_id": r"^NOTA-\d{3}$", "paciente_id": r"^PAC-\d{3}$", "medico_id": r"^MED-\d{2}$"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  run_id TEXT,
  nota_id TEXT NOT NULL,
  paciente_id TEXT NOT NULL,
  medico_id TEXT NOT NULL,
  protocol_version TEXT NOT NULL,
  proposed_outcome TEXT NOT NULL,
  event TEXT NOT NULL CHECK (event IN ('notice_created','seen','accepted','discarded')),
  reason_code TEXT NOT NULL DEFAULT ''
);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'append-only'); END;
"""


def _connect(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.executescript(_SCHEMA)
    return con


def record(db: Path, *, nota_id: str, paciente_id: str, medico_id: str, protocol_version: str,
           proposed_outcome: str, event: str, reason_code: str = "", run_id: str | None = None) -> None:
    """Append one event after validating that every field is an ID or a closed-list value."""
    for key, val in (("nota_id", nota_id), ("paciente_id", paciente_id), ("medico_id", medico_id)):
        if not re.match(_ID[key], val):
            raise ValueError(f"invalid {key}")
    if event not in EVENTS or reason_code not in REASONS:
        raise ValueError("invalid event or reason_code")
    with closing(_connect(db)) as con, con:
        con.execute(
            "INSERT INTO events (ts_utc, run_id, nota_id, paciente_id, medico_id, protocol_version, proposed_outcome, event, reason_code)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), run_id, nota_id, paciente_id, medico_id,
             protocol_version, proposed_outcome, event, reason_code))


def ensure_notice(db: Path, *, run_id: str, protocol_version: str, nota_id: str, paciente_id: str,
                  medico_id: str, proposed_outcome: str) -> bool:
    """Register notice_created once per (note, outcome, protocol version). Returns True if created."""
    with closing(_connect(db)) as con:
        exists = con.execute(
            "SELECT 1 FROM events WHERE nota_id=? AND proposed_outcome=? AND protocol_version=? AND event='notice_created'",
            (nota_id, proposed_outcome, protocol_version)).fetchone()
    if exists:
        return False
    record(db, nota_id=nota_id, paciente_id=paciente_id, medico_id=medico_id, protocol_version=protocol_version,
           proposed_outcome=proposed_outcome, event="notice_created", run_id=run_id)
    return True


def history(db: Path) -> list[dict]:
    """All events, newest first."""
    if not Path(db).exists():
        return []
    with closing(_connect(db)) as con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute("SELECT * FROM events ORDER BY id DESC")]


def current_status(db: Path) -> dict[str, str]:
    """Latest physician-facing status per note: pendiente | visto | acepta evaluar | descartado."""
    status: dict[str, str] = {}
    for ev in reversed(history(db)):
        status[ev["nota_id"]] = ACTION_LABEL[ev["event"]]
    return status
