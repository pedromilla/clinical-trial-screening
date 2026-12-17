"""Mis pacientes — página principal del médico tratante: a quién mirar primero, qué falta y su decisión, en una vista."""
from __future__ import annotations

import sqlite3

import pandas as pd
import streamlit as st

from common import (CRIT_COL, CRITERION_ORDER, DB, EXCLUSION_STATUS, FLAGS, OUTCOME, PRIORITY, STATUS, STATUS_ICON, audit,
                    criteria_map, esc, last_actions, notice_bar, objections, outcome_label, read, require_outputs,
                    utc, worklist_frame)
from theme import VERDICT, chip, segmented_bar, show, stacked_bars, tokens, verdict

A = require_outputs()
by_nota = {a["nota_id"]: a for a in A}
notices = {n["nota_id"]: n for n in (read("notices.json") or [])}
actions = last_actions()
objected = objections()
df_all = worklist_frame(A)
doctors = sorted(df_all["Médico"].unique())

flash = st.session_state.pop("flash", None)
if flash:
    st.toast(flash[1], icon=":material/check_circle:" if flash[0] == "ok" else ":material/info:")

# ------------------------------------------------------------------ header: who is looking
if st.session_state.get("medico") not in doctors:
    st.session_state["medico"] = doctors[0]
pending_by_doc = df_all[df_all["Revisión"] == "Pendiente"].groupby("Médico").size().to_dict()
head, pick = st.columns([1, 2.2], vertical_alignment="bottom")
head.title("Mis pacientes")
choice = pick.segmented_control("Médico tratante · entre paréntesis, avisos pendientes", doctors, key="medico",
                                format_func=lambda m: f"{m} ({pending_by_doc.get(m, 0)})")
medico = choice or st.session_state.get("last_medico", doctors[0])
st.session_state["last_medico"] = medico
notice_bar()

df = df_all[df_all["Médico"] == medico]
t = tokens()


def register(a: dict, event: str, reason_code: str = "") -> None:
    """Append one physician action; skip exact repeats and report storage errors without a traceback."""
    label = audit.ACTION_LABEL[event]
    last = actions.get(a["nota_id"])
    st.session_state["open_nota"] = a["nota_id"]
    if last and last["event"] == event and last["reason_code"] == reason_code:
        st.session_state["flash"] = ("info", f"{a['paciente_id']}: ya estaba registrado como «{label}». No se duplicó.")
        st.rerun()
    try:
        audit.record(DB, event=event, reason_code=reason_code, nota_id=a["nota_id"], paciente_id=a["paciente_id"],
                     medico_id=a["medico_id"], protocol_version=a["protocol_version"], proposed_outcome=a["outcome"])
    except (sqlite3.Error, ValueError, OSError):
        st.error("No se pudo registrar la decisión. Reintenta; si persiste, avisa a coordinación del estudio.", icon=":material/error:")
        return
    st.session_state["flash"] = ("ok", f"{a['paciente_id']}: registrado «{label}».")
    st.rerun()


def criteria_chips(a: dict) -> str:
    results = {r["criterion_id"]: r for r in a["criteria"]}
    rows = []
    for title, ctype in (("Inclusión", "inclusion"), ("Exclusión", "exclusion")):
        chips = []
        for cid in CRITERION_ORDER:
            r = results.get(cid)
            if r and r["criterion_type"] == ctype:
                role, sym = VERDICT[verdict(ctype, r["status"])]
                chips.append(chip(f"{sym} {CRIT_COL[cid]}", role))
        rows.append(f"<div style='margin:2px 0'><span style='color:{t['muted']};display:inline-block;width:68px;"
                    f"font-size:0.9rem'>{title}</span>{''.join(chips)}</div>")
    return "".join(rows)


def decision_panel(a: dict) -> None:
    nota = a["nota_id"]
    notice = notices.get(nota)
    last = actions.get(nota)
    if notice is None:
        st.markdown("**Sin aviso.** El resultado preliminar es «No candidato» con evidencia válida (ver citas).")
        if nota in objected:
            st.warning(f"**Descarte objetado** el {utc(objected[nota])}. El resultado del motor no cambia; la etiqueta "
                       "queda en esta ficha y en la tabla.", icon=":material/flag:")
        else:
            with st.popover("Objetar este «No candidato»", icon=":material/flag:", use_container_width=True):
                st.markdown("Registra que no estás de acuerdo con el descarte preliminar. El resultado del motor no cambia y "
                            "la ficha queda marcada como **objetada**. La objeción no se puede retirar.")
                if st.button("Confirmar objeción", type="primary", key=f"object_{nota}", use_container_width=True):
                    register(a, "objected")
        return
    st.markdown(f"**Aviso recibido** · {notice['word_count']} palabras")
    st.markdown(f"<div style='border-left:3px solid {t['blue']};padding:2px 10px;color:{t['muted']};font-size:0.95rem;"
                f"margin-bottom:8px'>{esc(notice['text'])}</div>", unsafe_allow_html=True)
    if last:
        reason = f" · {audit.REASONS[last['reason_code']]}" if last["reason_code"] else ""
        st.markdown(f"Tu decisión: **{audit.ACTION_LABEL[last['event']]}** · {utc(last['ts_utc'])}{reason}")
    else:
        st.markdown("Tu decisión: **ninguna todavía**")
    b1, b2 = st.columns(2)
    if b1.button("Marcar como visto", icon=":material/visibility:", key=f"seen_{nota}", use_container_width=True):
        register(a, "seen")
    if b2.button("Acepto evaluar", icon=":material/how_to_reg:", type="primary", key=f"accept_{nota}", use_container_width=True):
        register(a, "accepted")
    r1, r2 = st.columns([1.6, 1], vertical_alignment="bottom")
    reason = r1.selectbox("Motivo de descarte (opcional)", list(audit.REASONS), key=f"reason_{nota}",
                          format_func=lambda k: audit.REASONS[k] or "Sin motivo indicado")
    if r2.button("Descartar", icon=":material/block:", key=f"discard_{nota}", use_container_width=True):
        register(a, "discarded", reason)


def evidence_table(a: dict) -> pd.DataFrame:
    rows = []
    for r in sorted(a["criteria"], key=lambda r: (r["status"] != "sin_informacion", CRITERION_ORDER.index(r["criterion_id"]))):
        table = EXCLUSION_STATUS if r["criterion_type"] == "exclusion" else STATUS
        if r["evidence"] and r["evidence_source"] == "text":
            quote = " · ".join([r["evidence"], *r.get("additional_evidence", [])])
        elif r["evidence_source"] == "structured_field":
            quote = f"Campo estructurado: {r['evidence']}"
        else:
            quote = "— sin frase que lo respalde"
        flags = [FLAGS.get(f, f) for f in r["flags"] if not f.startswith("date_")]
        rows.append({"Criterio": CRIT_COL[r["criterion_id"]], "Estado": f"{STATUS_ICON[r['status']]} {table[r['status']]}",
                     "Cita literal de la nota": quote, "Lectura del motor": r["reason"], "Atención": " · ".join(flags) or "—"})
    return pd.DataFrame(rows)


def patient(row: pd.Series) -> None:
    a = by_nota[row["_nota"]]
    o = OUTCOME[a["outcome"]]
    nota = a["nota_id"]
    if a["pending"]:
        detail = " · falta: " + ", ".join(CRIT_COL[c] for c in a["pending"])
    elif a["failing"]:
        detail = " · descarta: " + ", ".join(CRIT_COL[c] for c in a["failing"])
    else:
        detail = ""
    state = row["Estado del aviso"]
    state = {"sin aviso": " · sin aviso", "objetado": ""}.get(state, f" · aviso {state}")  # objection already in the label
    label = (f":{o['md']}[{o['icon']}] **{a['paciente_id']}** · :{o['md']}-badge[{outcome_label(a['outcome'], nota in objected)}]"
             f"{state}{detail}")
    with st.expander(label, expanded=st.session_state.get("open_nota") == nota):
        hist = [e for e in audit.history(DB) if e["nota_id"] == nota]
        tab1, tab2, tab3 = st.tabs(["Resumen y decisión", "Citas literales", f"Historial ({len(hist)})"])
        with tab1:
            c1, c2 = st.columns([1.3, 1], gap="medium")
            with c1:
                st.markdown(f"**Conclusión del motor:** {esc(a['outcome_reason'])}.")
                st.markdown(criteria_chips(a), unsafe_allow_html=True)
                if a["pending"]:
                    st.markdown(":orange[**Qué falta para decidir:**] " + "; ".join(CRIT_COL[c] for c in a["pending"]))
                meta = [f"Protocolo {a['protocol_id']} v{a['protocol_version']}"]
                if a["icd10"]:
                    meta.append(f"CIE-10 {a['icd10']}")
                if a["review_priority"]:
                    meta.append(f"Prioridad {PRIORITY[a['review_priority']]}")
                st.caption(" · ".join(meta))
            with c2:
                decision_panel(a)
        with tab2:
            st.table(evidence_table(a).set_index("Criterio"))
        with tab3:
            if hist:
                h = pd.DataFrame(hist)[["ts_utc", "event", "reason_code"]]
                h["ts_utc"] = h["ts_utc"].map(utc)
                h["event"] = h["event"].map(audit.ACTION_LABEL)
                h["reason_code"] = h["reason_code"].map(lambda x: audit.REASONS.get(x) or "—")
                st.dataframe(h.rename(columns={"ts_utc": "Fecha y hora", "event": "Acción", "reason_code": "Motivo"}),
                             hide_index=True, use_container_width=True)
            else:
                st.caption("Sin eventos: los no candidatos no generan aviso.")


# ------------------------------------------------------------------ top: list (left) + overview charts (right)
left, right = st.columns([1.9, 1], gap="large")
with left:
    st.subheader("Pacientes por orden de importancia",
                 help="Arriba los avisos pendientes (primero posibles candidatos, luego casos por revisar con menos datos "
                      "faltantes), después los vistos, los ya decididos y al final los no candidatos. Despliega un paciente "
                      "para ver la conclusión del motor, los 7 criterios, las citas literales y registrar tu decisión.")
    for _, row in df.iterrows():
        patient(row)

with right:
    n = len(df)
    counts = df["_outcome"].value_counts().to_dict()
    st.subheader(f"{n} pacientes", help="Resultado preliminar del motor para tus pacientes. Verde: posible candidato; ámbar: "
                                         "falta información (revisar); gris: no candidato preliminar. El número es la cantidad.")
    segmented_bar([("Posible candidato", counts.get("posible_candidato", 0), "ok"), ("Revisar", counts.get("revisar", 0), "warn"),
                   ("No candidato", counts.get("no_candidato", 0), "neutral")])
    st.subheader("Qué frena a mis pacientes",
                 help="Por criterio, cuántos de tus pacientes tienen el dato faltante (ámbar, se resuelve revisando la ficha) o "
                      "un valor que los descarta (gris). Las barras más largas son los criterios que más pesan.")
    miss = {c: int((df[f"_v_{c}"] == "sin_informacion").sum()) for c in CRITERION_ORDER}
    against = {c: int((df[f"_v_{c}"] == "desfavorable").sum()) for c in CRITERION_ORDER}
    crits = sorted((c for c in CRITERION_ORDER if miss[c] + against[c]), key=lambda c: -(miss[c] + against[c]))
    if crits:
        show(stacked_bars([CRIT_COL[c] for c in crits], [("Falta el dato", [miss[c] for c in crits], "warn"),
                                                         ("Lo descarta", [against[c] for c in crits], "neutral")]))
    else:
        st.success("Ningún criterio frena a tus pacientes.", icon=":material/task_alt:")

# ------------------------------------------------------------------ bottom: full-width summary table
st.subheader("Resumen de mis pacientes",
             help="La barra muestra el avance de tus avisos: pendiente (sin abrir), visto, acepta evaluar o descartado. "
                  "En la tabla, cada criterio es una celda de color: ✔ a favor del ingreso, ✖ en contra, ? falta el dato, "
                  "– no aplica. «Revisado» = ya aceptaste evaluar o descartaste.")
notified = df[df["Revisión"] != "Sin aviso"]
by_state = notified["Estado del aviso"].value_counts().to_dict()
reviewed = int((notified["Revisión"] == "Revisado").sum())
segmented_bar([("Pendiente", by_state.get("pendiente", 0), "pending"), ("Visto", by_state.get("visto", 0), "seen"),
               ("Acepta evaluar", by_state.get("acepta evaluar", 0), "accepted"),
               ("Descartado", by_state.get("descartado", 0), "discarded")],
              caption=f"{reviewed} de {len(notified)} avisos revisados · {n - len(notified)} pacientes sin aviso "
                      f"(no candidatos preliminares)")
options = {"Todos": n, "Pendientes": int((df["Revisión"] == "Pendiente").sum()), "Revisados": reviewed,
           "Sin aviso": n - len(notified)}
show_ = st.segmented_control("Mostrar", list(options), default="Todos", key="table_filter",
                             format_func=lambda k: f"{k} ({options[k]})") or "Todos"
view = df if show_ == "Todos" else df[df["Revisión"] == {"Pendientes": "Pendiente", "Revisados": "Revisado",
                                                           "Sin aviso": "Sin aviso"}[show_]]
if view.empty:
    st.info("No hay pacientes en este grupo.")
else:
    styler, shown = criteria_map(view)
    st.dataframe(styler, hide_index=True, use_container_width=True, height=min(38 + 35 * len(shown), 560),
                 column_config={"Pendiente de revisión": st.column_config.TextColumn("Qué falta"),
                                "Motivo de descarte": st.column_config.TextColumn("Qué lo descarta")})
    st.caption("✔ a favor del ingreso · ✖ en contra (descarta) · ? falta el dato · – no aplica. Guía completa en «Guía rápida».")
