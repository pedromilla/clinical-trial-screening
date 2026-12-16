"""Pantalla 3 — Ficha de preevaluación: resultado, qué falta, evidencia literal y decisión del médico."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from common import (CRITERION_ORDER, DB, FLAGS, OUTCOME, PRIORITY, audit, display_names, page_header, protocol, read,
                    require_outputs, short_names, status_text, worklist_frame)

page_header("Ficha de preevaluación")
A = require_outputs()
by_nota = {a["nota_id"]: a for a in A}
df = worklist_frame(A)
codes = list(df["_nota"])
labels = {r["_nota"]: f"{r['Código']} · {r['Resultado']}" for _, r in df.iterrows()}
default = st.session_state.get("selected_nota", codes[0])
nota = st.selectbox("Paciente", codes, index=codes.index(default) if default in codes else 0, format_func=labels.get)
st.session_state["selected_nota"] = nota
a = by_nota[nota]
o = OUTCOME[a["outcome"]]
names, displays = short_names(), display_names()

# 1 — Preliminary outcome (text + icon + color)
with st.container(border=True):
    st.markdown(f"<div style='background:{o['bg']};color:{o['color']};padding:10px 14px;border-radius:6px;font-size:1.25rem;"
                f"font-weight:600'>{a['paciente_id']} — {o['label']}</div>", unsafe_allow_html=True)
    st.markdown(f"**Conclusión del motor:** {a['outcome_reason']}.")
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

# 3 — Per-criterion evidence
results = {r["criterion_id"]: r for r in a["criteria"]}
for title, ctype in (("Criterios de inclusión", "inclusion"), ("Criterios de exclusión", "exclusion")):
    st.subheader(title)
    for cid in [c for c in CRITERION_ORDER if c in results and results[c]["criterion_type"] == ctype]:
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
                c2.markdown("Evidencia extraída · cita literal de la nota")
                c2.markdown(f"> {r['evidence']}")
                for extra in r.get("additional_evidence", []):
                    c2.markdown(f"> {extra}")
            elif r["evidence_source"] == "structured_field":
                c2.markdown(f"Evidencia · campo estructurado: `{r['evidence']}`")
            else:
                c2.markdown("Evidencia · *no hay una frase en la nota que respalde este criterio*")
            c2.caption(f"Conclusión del motor: {r['reason']}")
            shown = [FLAGS.get(f, f) for f in r["flags"] if not f.startswith("date_")]
            if shown:
                c2.caption("Atención: " + " · ".join(shown))

# 4 — Notice and physician decision (traceable, closed list, no free text)
st.subheader("Aviso y decisión del médico")
notice = next((n for n in (read("notices.json") or []) if n["nota_id"] == nota), None)
if notice is None:
    st.info("Sin aviso: el resultado preliminar es «No candidato». La evidencia queda disponible para auditoría.")
else:
    st.markdown(f"> {notice['text']}")
    st.caption(f"{notice['word_count']} palabras (máximo {protocol().notice['max_words']}).")
    kw = dict(nota_id=a["nota_id"], paciente_id=a["paciente_id"], medico_id=a["medico_id"],
              protocol_version=a["protocol_version"], proposed_outcome=a["outcome"])
    b1, b2, b3, b4 = st.columns([1, 1, 1.4, 1])
    if b1.button("Marcar como visto", icon=":material/visibility:", use_container_width=True):
        audit.record(DB, event="seen", **kw)
        st.toast("Registrado: visto")
    if b2.button("Acepto evaluar", icon=":material/how_to_reg:", type="primary", use_container_width=True):
        audit.record(DB, event="accepted", **kw)
        st.toast("Registrado: acepta evaluar")
    reason = b3.selectbox("Motivo de descarte", [k for k in audit.REASONS if k], format_func=audit.REASONS.get,
                          label_visibility="collapsed")
    if b4.button("Descartar", icon=":material/block:", use_container_width=True):
        audit.record(DB, event="discarded", reason_code=reason, **kw)
        st.toast("Registrado: descartado")
    hist = [e for e in audit.history(DB) if e["nota_id"] == nota]
    if hist:
        h = pd.DataFrame(hist)[["ts_utc", "event", "reason_code", "proposed_outcome"]]
        h["event"] = h["event"].map(audit.ACTION_LABEL)
        h["reason_code"] = h["reason_code"].map(lambda x: audit.REASONS.get(x, x))
        st.dataframe(h.rename(columns={"ts_utc": "Fecha y hora (UTC)", "event": "Acción", "reason_code": "Motivo",
                                       "proposed_outcome": "Resultado propuesto"}), hide_index=True, use_container_width=True)
