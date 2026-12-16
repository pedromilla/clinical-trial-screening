"""Pantalla 3 — Ficha de preevaluación: resultado, qué falta, decisión del médico y evidencia literal."""
from __future__ import annotations

import sqlite3

import pandas as pd
import streamlit as st

from common import (CRITERION_ORDER, DB, FLAGS, OUTCOME, PRIORITY, audit, display_names, objections, outcome_label,
                    page_header, protocol, read, require_outputs, status_text, utc, worklist_frame)

page_header("Ficha de preevaluación")
A = require_outputs()
by_nota = {a["nota_id"]: a for a in A}
df = worklist_frame(A)
codes = list(df["_nota"])
labels = {r["_nota"]: f"{r['Código']} · {r['Resultado']}" for _, r in df.iterrows()}
default = st.session_state.get("selected_nota", codes[0])
nota = st.selectbox("Paciente (también se puede elegir con el teclado)", codes,
                    index=codes.index(default) if default in codes else 0, format_func=labels.get)
st.session_state["selected_nota"] = nota
a = by_nota[nota]
o = OUTCOME[a["outcome"]]
displays = display_names()
hist = [e for e in audit.history(DB) if e["nota_id"] == nota]
physician = [e for e in hist if e["event"] != "notice_created"]
last = physician[-1] if physician else None
objected_at = objections().get(nota) if a["outcome"] == "no_candidato" else None

# 1 — Preliminary outcome (text + icon + color) and the current physician decision
with st.container(border=True):
    st.markdown(f"<div role='status' style='background:{o['bg']};color:{o['color']};padding:10px 14px;border-radius:6px;"
                f"font-size:1.25rem;font-weight:600'>{a['paciente_id']} — {outcome_label(a['outcome'], bool(objected_at))}</div>", unsafe_allow_html=True)
    st.markdown(f"**Conclusión del motor:** {a['outcome_reason']}.")
    if last:
        reason = f" · motivo: {audit.REASONS[last['reason_code']]}" if last["reason_code"] else ""
        st.markdown(f"**Decisión registrada del médico:** {audit.ACTION_LABEL[last['event']]} · {utc(last['ts_utc'])}{reason}")
    else:
        st.markdown("**Decisión registrada del médico:** ninguna todavía")
    meta = [f"Médico tratante: {a['medico_id']}", f"Protocolo {a['protocol_id']} v{a['protocol_version']}"]
    if a["icd10"]:
        meta.append(f"Diagnóstico codificado: CIE-10 {a['icd10']} (DM2 mencionada en la nota)")
    if a["review_priority"]:
        meta.append(f"Prioridad de revisión: {PRIORITY[a['review_priority']]}")
    st.caption(" · ".join(meta))

# 2 — What is missing
if a["pending"]:
    st.error("**Qué falta para decidir:** " + "; ".join(displays[c] for c in a["pending"]), icon=":material/help:")
elif a["outcome"] == "posible_candidato":
    st.success("Todos los criterios tienen evidencia. Falta solo la revisión del médico.", icon=":material/task_alt:")

# 3 — Notice and physician decision (traceable, closed list, no free text), above the evidence
st.subheader("Aviso y decisión del médico")
flash = st.session_state.pop("flash", None)
if flash and flash[0] == nota:
    (st.success if flash[1] == "ok" else st.info)(flash[2], icon=":material/check:" if flash[1] == "ok" else ":material/info:")
notice = next((n for n in (read("notices.json") or []) if n["nota_id"] == nota), None)


def register(event: str, reason_code: str = "") -> None:
    """Append one physician action; skip exact repeats and report storage errors without a traceback."""
    label = audit.ACTION_LABEL[event]
    if last and last["event"] == event and last["reason_code"] == reason_code:
        st.session_state["flash"] = (nota, "info", f"Ya estaba registrado como «{label}». No se creó un evento duplicado.")
        st.rerun()
    try:
        audit.record(DB, event=event, reason_code=reason_code, nota_id=a["nota_id"], paciente_id=a["paciente_id"],
                     medico_id=a["medico_id"], protocol_version=a["protocol_version"], proposed_outcome=a["outcome"])
    except (sqlite3.Error, ValueError, OSError):
        st.error("No se pudo registrar la decisión. Reintenta; si persiste, avisa a coordinación del estudio.",
                 icon=":material/error:")
        return
    st.session_state["flash"] = (nota, "ok", f"Registrado: {label}.")
    st.rerun()


if notice is None:
    st.info("Sin aviso: el resultado preliminar es «No candidato» con evidencia válida de una exclusión o inclusión "
            "incumplida (ver abajo). La ficha queda disponible para auditoría y revisión médica.", icon=":material/info:")
    if objected_at:
        st.warning(f"**Descarte objetado por el médico tratante** el {utc(objected_at)}. El resultado del motor no cambia; "
                   "la etiqueta «objetado» queda en esta ficha y en la lista de trabajo.", icon=":material/flag:")
    elif a["outcome"] == "no_candidato":
        with st.popover("Objetar este «No candidato»", icon=":material/flag:"):
            st.markdown("Registra que no estás de acuerdo con el descarte preliminar. El resultado del motor no cambia "
                        "y la ficha queda marcada como **objetada**. La objeción no se puede retirar.")
            if st.button("Confirmar objeción", type="primary", use_container_width=True):
                register("objected")
else:
    st.markdown(f"> {notice['text']}")
    st.caption(f"{notice['word_count']} palabras (máximo {protocol().notice['max_words']}).")
    b1, b2, b3, b4 = st.columns([1, 1, 1.4, 1])
    if b1.button("Marcar como visto", icon=":material/visibility:", use_container_width=True):
        register("seen")
    if b2.button("Acepto evaluar", icon=":material/how_to_reg:", type="primary", use_container_width=True):
        register("accepted")
    reason = b3.selectbox("Motivo de descarte (opcional)", list(audit.REASONS),
                          format_func=lambda k: audit.REASONS[k] or "Sin motivo indicado")
    if b4.button("Descartar", icon=":material/block:", use_container_width=True):
        register("discarded", reason)

# 4 — Per-criterion evidence: pending criteria first; literal quote and engine reading clearly separated
results = {r["criterion_id"]: r for r in a["criteria"]}
for title, ctype in (("Criterios de inclusión", "inclusion"), ("Criterios de exclusión", "exclusion")):
    st.subheader(title)
    ids = [c for c in CRITERION_ORDER if c in results and results[c]["criterion_type"] == ctype]
    for cid in sorted(ids, key=lambda c: results[c]["status"] != "sin_informacion"):
        r = results[cid]
        with st.container(border=True):
            c1, c2 = st.columns([1, 3])
            c1.markdown(f"**{displays[cid]}**")
            c1.markdown(status_text(ctype, r["status"]))
            if r.get("normalized_value") is not None and r.get("unit") not in (None, "fecha"):
                c1.caption(f"Valor extraído: {r['extracted_value']} {r['unit']}")
            elif r.get("extracted_value"):
                c1.caption(f"Valor extraído: {r['extracted_value']}")
            if r["evidence"] and r["evidence_source"] == "text":
                c2.markdown(":material/format_quote: **Cita literal de la nota**")
                c2.markdown(f"> {r['evidence']}")
                for extra in r.get("additional_evidence", []):
                    c2.markdown(f"> {extra}")
            elif r["evidence_source"] == "structured_field":
                c2.markdown(f":material/table: **Campo estructurado del registro:** `{r['evidence']}`")
            else:
                c2.markdown(":material/format_quote: **Cita literal de la nota:** *no hay una frase que respalde este criterio*")
            c2.markdown(f":material/settings: **Lectura del motor:** {r['reason']}")
            shown = [FLAGS.get(f, f) for f in r["flags"] if not f.startswith("date_")]
            if shown:
                c2.markdown(":material/warning: **Atención:** " + " · ".join(shown))

if hist:
    with st.expander(f"Historial de esta nota ({len(hist)} eventos)"):
        h = pd.DataFrame(hist)[["ts_utc", "event", "reason_code", "proposed_outcome"]]
        h["event"] = h["event"].map(audit.ACTION_LABEL)
        h["reason_code"] = h["reason_code"].map(lambda x: audit.REASONS.get(x) or "—")
        h["proposed_outcome"] = h["proposed_outcome"].map(lambda x: OUTCOME[x]["label"])
        st.dataframe(h.rename(columns={"ts_utc": "Fecha y hora (UTC)", "event": "Acción", "reason_code": "Motivo",
                                       "proposed_outcome": "Resultado propuesto"}), hide_index=True, use_container_width=True)
