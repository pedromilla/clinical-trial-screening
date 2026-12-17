"""Shared UI helpers: data loading, labels, the physician worklist frame and the fixed one-line disclaimer."""
from __future__ import annotations

import html
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

from theme import OUTCOME_ROLE, VERDICT, tokens, verdict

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
    "posible_candidato": {"label": "Posible candidato", "icon": ":material/check_circle:", "md": "green"},
    "revisar": {"label": "Revisar", "icon": ":material/help:", "md": "orange"},
    "no_candidato": {"label": "No candidato (preliminar)", "icon": ":material/do_not_disturb_on:", "md": "gray"},
}
OBJECTED_LABEL = "objetado por el médico"
STATUS = {"cumple": "Cumple", "no_cumple": "No cumple", "sin_informacion": "Sin información", "no_aplica": "No aplica"}
# For exclusions «cumple» means the exclusion IS present: say it in words.
EXCLUSION_STATUS = {"cumple": "Exclusión presente", "no_cumple": "Exclusión descartada", "sin_informacion": "Sin información",
                    "no_aplica": "No aplica"}
STATUS_ICON = {"cumple": "✔", "no_cumple": "✖", "sin_informacion": "?", "no_aplica": "–"}
PRIORITY = {"alta": "Alta · 1 dato pendiente", "media": "Media", "baja": "Baja · ≥ 3 pendientes"}
# Short column names for the criteria map (table and charts).
CRIT_COL = {"INC_AGE": "Edad", "INC_DX": "DM2 ≥ 1 año", "INC_HBA1C": "HbA1c", "EXC_PREG": "Embarazo", "EXC_RENAL": "Renal",
            "EXC_INSULIN": "Insulina", "EXC_STUDY": "Otro estudio"}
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
REVIEWED = ("acepta evaluar", "descartado")


def notice_bar() -> None:
    """Fixed one-line disclaimer (and the demo note) instead of stacked banners."""
    t = tokens()
    demo = ""
    if DEMO:
        run = (read("run_manifest.json") or {}).get("timestamp_utc", "")[:10]
        demo = (f" &nbsp;·&nbsp; <b>Demo pública</b>: resultados precalculados el {run}; las decisiones que registres se borran "
                "al reiniciar la app.")
    st.markdown(
        f"<div role='note' style='background:{t['bg2']};border:1px solid {t['border']};border-radius:8px;padding:6px 12px;"
        f"font-size:0.92rem;color:{t['muted']};margin:-0.25rem 0 0.75rem'><b style='color:{t['text']}'>Preevaluación automática "
        "sobre datos 100 % ficticios.</b> No es un diagnóstico ni una decisión: la elegibilidad la determina el equipo médico. "
        f"Nunca contactar pacientes desde esta herramienta.{demo}</div>", unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None) -> None:
    """Title, optional subtitle and the fixed disclaimer."""
    st.title(title)
    if subtitle:
        st.caption(subtitle)
    notice_bar()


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



def display_names() -> dict[str, str]:
    return {c.id: c.display for c in protocol().criteria}


def notice_status() -> dict[str, str]:
    return audit.current_status(DB)


def objections() -> dict[str, str]:
    """Notes whose «No candidato» the treating physician objected, with the first objection time (UTC)."""
    return audit.objections(DB, protocol().version)


def last_actions() -> dict[str, dict]:
    """Latest physician event per note (notice creation excluded)."""
    found: dict[str, dict] = {}
    for ev in audit.history(DB):  # newest first
        if ev["event"] != "notice_created":
            found.setdefault(ev["nota_id"], ev)
    return found


def utc(ts: str) -> str:
    """ISO timestamp from the audit log as «AAAA-MM-DD hh:mm UTC»."""
    return f"{ts[:16].replace('T', ' ')} UTC"


def outcome_label(outcome: str, objected: bool) -> str:
    """Outcome label; an objected «No candidato» always carries the objection tag."""
    label = OUTCOME[outcome]["label"]
    return f"{label} · {OBJECTED_LABEL}" if objected and outcome == "no_candidato" else label


def review_state(status: str) -> str:
    """Pendiente (no decision yet), Revisado (accepted or discarded) or Sin aviso (preliminary «No candidato»)."""
    if status in REVIEWED:
        return "Revisado"
    return "Pendiente" if status in ("pendiente", "visto") else "Sin aviso"


def worklist_frame(assessments: list[dict]) -> pd.DataFrame:
    """One row per note, in order of importance for the physician (IDs and states only)."""
    status = notice_status()
    objected = objections()
    actions = last_actions()
    rank = {"posible_candidato": 0, "revisar": 1, "no_candidato": 2}
    prank = {"alta": 0, "media": 1, "baja": 2, None: 3}
    group = {"pendiente": 0, "visto": 1, "acepta evaluar": 2, "descartado": 2}
    rows = []
    for a in assessments:
        st_ = status.get(a["nota_id"], "sin aviso")
        if a["outcome"] == "no_candidato":
            st_ = "objetado" if a["nota_id"] in objected else "sin aviso"
        results = {r["criterion_id"]: r for r in a["criteria"]}
        last = actions.get(a["nota_id"])
        rows.append({
            "Código": a["paciente_id"],
            "Resultado": outcome_label(a["outcome"], a["nota_id"] in objected),
            "Estado del aviso": st_,
            "Revisión": review_state(st_),
            "Última acción": last["ts_utc"][:16].replace("T", " ") if last else "—",
            "Prioridad": PRIORITY.get(a["review_priority"], "—"),
            "Pendiente de revisión": ", ".join(CRIT_COL[c] for c in a["pending"]) or "—",
            "Motivo de descarte": ", ".join(CRIT_COL[c] for c in a["failing"]) or "—",
            "Médico": a["medico_id"],
            **{f"_v_{cid}": verdict(results[cid]["criterion_type"], results[cid]["status"]) for cid in CRITERION_ORDER if cid in results},
            "_outcome": a["outcome"], "_rank": rank[a["outcome"]], "_prank": prank[a["review_priority"]],
            "_group": group.get(st_, 3 if st_ == "sin aviso" else 4), "_nota": a["nota_id"], "_n_pending": len(a["pending"]),
        })
    return (pd.DataFrame(rows).sort_values(["_group", "_rank", "_prank", "_n_pending", "Código"]).reset_index(drop=True))


def criteria_map(df: pd.DataFrame) -> tuple:
    """Styled table: one colored cell per criterion (✔ favorable, ✖ against, ? missing, – not applicable)."""
    t = tokens()
    cols = [CRIT_COL[c] for c in CRITERION_ORDER]
    view = df.rename(columns={f"_v_{c}": CRIT_COL[c] for c in CRITERION_ORDER})
    shown = view[["Código", "Resultado", "Revisión", "Estado del aviso", "Última acción", *cols, "Pendiente de revisión",
                  "Motivo de descarte"]].copy()
    for c in cols:
        shown[c] = shown[c].map(lambda v: VERDICT[v][1])
    role_of = {sym: role for role, sym in VERDICT.values()}

    def cell(sym: str) -> str:
        role = role_of.get(sym)
        if role is None:
            return ""
        bg = t["na_bg"] if role == "na" else t[f"{role}_bg"]
        fg = t["muted"] if role == "na" else t[f"{role}_text"]
        return f"background-color:{bg};color:{fg};text-align:center;font-weight:600"

    def outcome_cell(label: str) -> str:
        key = next((k for k, o in OUTCOME.items() if label.startswith(o["label"])), None)
        role = OUTCOME_ROLE.get(key or "", "neutral")
        return f"color:{t[f'{role}_text']};font-weight:600"

    def review_cell(v: str) -> str:
        return {"Pendiente": "font-weight:600", "Revisado": f"color:{t['link']};font-weight:600"}.get(v, f"color:{t['muted']}")

    styler = shown.style.map(cell, subset=cols).map(outcome_cell, subset=["Resultado"]).map(review_cell, subset=["Revisión"])
    return styler, shown




def esc(text: str) -> str:
    """HTML-escape text placed inside markup."""
    return html.escape(text or "")
