"""Shared UI helpers: data loading, labels, status badges and the fixed disclaimer."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from isec import audit  # noqa: E402
from isec.config import load_protocol  # noqa: E402

LIVE_OUT = ROOT / "data" / "output"
DEMO_OUT = ROOT / "demo" / "output"
# Public demo (DEC-025): without a local run, the app reads the versioned snapshot of protected outputs.
DEMO = not (LIVE_OUT / "assessments.json").exists() and (DEMO_OUT / "assessments.json").exists()
OUT = DEMO_OUT if DEMO else LIVE_OUT
DB = ROOT / "data" / "runtime" / "audit.db"
REPORTS = ROOT / "reports"
JUNIT = next((p for p in (REPORTS / "junit.xml", ROOT / "demo" / "junit.xml") if p.exists()), REPORTS / "junit.xml")

OUTCOME = {
    "posible_candidato": {"label": "Posible candidato", "icon": ":material/check_circle:", "color": "#0a7d1f", "bg": "#e6f4e9"},
    "revisar": {"label": "Revisar", "icon": ":material/error:", "color": "#8a5a00", "bg": "#fff4d6"},
    "no_candidato": {"label": "No candidato (preliminar)", "icon": ":material/do_not_disturb_on:", "color": "#4b5563", "bg": "#eef0f3"},
}
OBJECTED_LABEL = "objetado por el médico"
STATUS = {
    "cumple": "Cumple",
    "no_cumple": "No cumple",
    "sin_informacion": "Sin información",
    "no_aplica": "No aplica",
}
# For exclusions «cumple» means the exclusion IS present: say it in words.
EXCLUSION_STATUS = {
    "cumple": "Exclusión presente",
    "no_cumple": "Exclusión descartada",
    "sin_informacion": "Sin información",
    "no_aplica": "No aplica",
}
STATUS_ICON = {"cumple": "✔", "no_cumple": "✖", "sin_informacion": "?", "no_aplica": "–"}
PRIORITY = {"alta": "Alta · 1 dato pendiente", "media": "Media", "baja": "Baja · ≥ 3 pendientes"}
FLAGS = {
    "contradiction": "Evidencia contradictoria en la nota",
    "imprecise_date": "La fecha (mes o año) cruza el umbral",
    "unit_inferred": "Unidad no escrita: se asumió la del protocolo",
    "implicit_med_list": "Inferido de una lista de medicamentos sin insulina",
    "dm2_without_date": "DM2 sin fecha de diagnóstico",
    "evidence_rejected": "Cita rechazada por contener datos protegidos",
    "historical": "Valor o mención descrita como previa",
    "insulin_historical": "Insulina suspendida o histórica",
    "insulin_irrealis": "Insulina planificada, no en uso",
    "insulin_uncertain": "Mención incierta de insulina",
    "insulin_unrecognized": "Término de insulina no reconocido",
    "creatinine_only": "Solo creatinina: el protocolo exige VFG",
    "renal_text_without_vfg": "Insuficiencia renal descrita sin VFG",
    "age_unknown_applicability": "Sin edad no se sabe si el criterio aplica",
    "sex_conflict": "Sexo estructurado distinto del texto",
    "current_only_negation": "Solo se niega participación actual",
    "past_without_date": "Participación previa sin fecha de término",
    "open_med_list": "Lista de medicamentos abierta («otros/etc.»)",
    "operator_value": "Valor informado con operador (<, >)",
    "target_value_ignored": "Se ignoró una meta terapéutica",
    "multiple_values": "Varios valores concordantes",
    "other_diabetes_type": "Otro tipo de diabetes",
    "diabetes_type_unspecified": "Diabetes sin tipo especificado",
    "pending_test": "Test solicitado sin resultado",
    "uncertain": "Mención incierta",
    "date_day": "Fecha exacta",
    "date_month": "Fecha con precisión de mes",
    "date_year": "Fecha con precisión de año",
    "date_relative": "Fecha relativa («hace N»)",
}
CRITERION_ORDER = ["INC_AGE", "INC_DX", "INC_HBA1C", "EXC_PREG", "EXC_RENAL", "EXC_INSULIN", "EXC_STUDY"]


def page_header(title: str, subtitle: str | None = None) -> None:
    """Title plus the fixed, always-visible disclaimer."""
    st.title(title)
    if subtitle:
        st.caption(subtitle)
    st.info("**Preevaluación automática sobre datos 100 % ficticios.** No es un diagnóstico ni una decisión: "
            "la elegibilidad la determina exclusivamente el equipo médico. Nunca contactar pacientes desde esta herramienta.",
            icon=":material/info:")
    if DEMO:
        run = (read("run_manifest.json") or {}).get("timestamp_utc", "")[:10]
        st.warning(f"**Demo pública con resultados precalculados** (procesados localmente el {run}). Las decisiones que "
                   "registres son temporales: se borran cuando la app se reinicia.", icon=":material/science:")


@st.cache_resource
def protocol():
    return load_protocol(ROOT / "config" / "protocols" / "EST-01.yaml")


@st.cache_data
def load_json(name: str, mtime: float):  # mtime busts the cache when the pipeline re-runs
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def read(name: str):
    path = OUT / name
    if not path.exists():
        return None
    return load_json(name, path.stat().st_mtime)


@st.cache_resource
def seed_demo_notices() -> bool:
    """Demo mode: register the precomputed notices once per process, as the local pipeline does."""
    try:
        for n in read("notices.json") or []:
            audit.ensure_notice(DB, run_id=(read("run_manifest.json") or {}).get("run_id", "demo"),
                                protocol_version=protocol().version, nota_id=n["nota_id"], paciente_id=n["paciente_id"],
                                medico_id=n["medico_id"], proposed_outcome=n["outcome"])
    except (sqlite3.Error, OSError, ValueError):
        return False
    return True


def require_outputs() -> list[dict]:
    """Assessments or a clear empty state with the command to generate them."""
    data = read("assessments.json")
    if data is None:
        st.info("Aún no hay resultados. Ejecuta el procesamiento local:")
        st.code(".venv\\Scripts\\python -m isec run", language="powershell")
        st.stop()
    if DEMO and not seed_demo_notices():
        st.warning("No se pudo preparar el registro temporal de avisos; las decisiones no se guardarán en esta sesión.")
    return data


def short_names() -> dict[str, str]:
    return {c.id: c.short for c in protocol().criteria}


def display_names() -> dict[str, str]:
    return {c.id: c.display for c in protocol().criteria}


def notice_status() -> dict[str, str]:
    return audit.current_status(DB)


def objections() -> dict[str, str]:
    """Notes whose «No candidato» the treating physician objected, with the first objection time (UTC)."""
    return audit.objections(DB, protocol().version)


def utc(ts: str) -> str:
    """ISO timestamp from the audit log as «AAAA-MM-DD hh:mm UTC»."""
    return f"{ts[:16].replace('T', ' ')} UTC"


def outcome_label(outcome: str, objected: bool) -> str:
    """Outcome label; an objected «No candidato» always carries the objection tag."""
    label = OUTCOME[outcome]["label"]
    return f"{label} · {OBJECTED_LABEL}" if objected and outcome == "no_candidato" else label


def worklist_frame(assessments: list[dict]) -> pd.DataFrame:
    """One row per note for tables and filters (IDs and states only)."""
    names = short_names()
    status = notice_status()
    objected = objections()
    rank = {"posible_candidato": 0, "revisar": 1, "no_candidato": 2}
    prank = {"alta": 0, "media": 1, "baja": 2, None: 3}
    rows = []
    for a in assessments:
        rows.append({
            "Código": a["paciente_id"],
            "Resultado": outcome_label(a["outcome"], a["nota_id"] in objected),
            "Prioridad": PRIORITY.get(a["review_priority"], "—"),
            "Pendiente de revisión": ", ".join(names[c] for c in a["pending"]) or "—",
            "Motivo de descarte": ", ".join(names[c] for c in a["failing"]) or "—",
            "Estado del aviso": status.get(a["nota_id"], "sin aviso"),
            "Médico": a["medico_id"],
            "_outcome": a["outcome"], "_rank": rank[a["outcome"]], "_prank": prank[a["review_priority"]],
            "_nota": a["nota_id"], "_n_pending": len(a["pending"]),
        })
    return pd.DataFrame(rows).sort_values(["_rank", "_prank", "_n_pending", "Código"]).reset_index(drop=True)


def outcome_badge(outcome: str) -> str:
    o = OUTCOME[outcome]
    return f"{o['icon']} **{o['label']}**"


def status_text(ctype: str, status: str) -> str:
    table = EXCLUSION_STATUS if ctype == "exclusion" else STATUS
    return f"{STATUS_ICON[status]} {table[status]}"
