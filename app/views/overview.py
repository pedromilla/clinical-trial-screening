"""Resumen ejecutivo (coordinación): qué está pasando en el estudio, dónde se concentra la revisión y cómo avanzan los médicos."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from common import CRIT_COL, CRITERION_ORDER, page_header, read, require_outputs, worklist_frame
from theme import segmented_bar, show, stacked_bars

page_header("Resumen ejecutivo", "Estudio ficticio EST-01 · diabetes mellitus tipo 2 (CIE-10 E11)")
A = require_outputs()
manifest = read("run_manifest.json") or {}
df = worklist_frame(A)
n = len(A)
counts = df["_outcome"].value_counts().to_dict()
cand, review, nocand = counts.get("posible_candidato", 0), counts.get("revisar", 0), counts.get("no_candidato", 0)
notified = df[df["Revisión"] != "Sin aviso"]
decided = int((notified["Revisión"] == "Revisado").sum())

c = st.columns(5)
c[0].metric("Notas procesadas", n)
c[1].metric("Posibles candidatos", cand)
c[2].metric("Por revisar", review)
c[3].metric("No candidatos (preliminar)", nocand)
c[4].metric("Avisos ya decididos", f"{decided} de {len(notified)}",
            help="Avisos en que el médico tratante aceptó evaluar o descartó. Los no candidatos preliminares no generan aviso.")

left, right = st.columns(2, gap="large")
with left:
    st.subheader(f"{cand + review} de {n} notas llegan al médico tratante",
                 help="Toda la cohorte en una barra. Verde y ámbar generan aviso al médico; gris queda para auditoría. "
                      "El número dentro de cada tramo es la cantidad de notas.")
    segmented_bar([("Posible candidato", cand, "ok"), ("Revisar", review, "warn"), ("No candidato (preliminar)", nocand, "neutral")],
                  caption="Los no candidatos preliminares tienen evidencia literal de una inclusión incumplida o una exclusión presente.")
    st.subheader("Resultado por médico tratante",
                 help="Una fila por médico: cuántos de sus pacientes quedan en cada resultado preliminar. Barras más largas = "
                      "más pacientes; el tramo ámbar es la carga de revisión.")
    docs = sorted(df["Médico"].unique())
    by = df.groupby(["Médico", "_outcome"]).size().unstack(fill_value=0).reindex(docs, fill_value=0)
    show(stacked_bars(docs, [("Posible candidato", by.get("posible_candidato", pd.Series(0, docs)).tolist(), "ok"),
                             ("Revisar", by.get("revisar", pd.Series(0, docs)).tolist(), "warn"),
                             ("No candidato", by.get("no_candidato", pd.Series(0, docs)).tolist(), "neutral")]))

with right:
    miss = {cid: int((df[f"_v_{cid}"] == "sin_informacion").sum()) for cid in CRITERION_ORDER}
    against = {cid: int((df[f"_v_{cid}"] == "desfavorable").sum()) for cid in CRITERION_ORDER}
    crits = sorted((cid for cid in CRITERION_ORDER if miss[cid] + against[cid]), key=lambda cid: -(miss[cid] + against[cid]))
    top = max(miss.values()) if miss else 0
    leaders = [CRIT_COL[cid] for cid in CRITERION_ORDER if top and miss[cid] == top]
    headline = ("No hay datos faltantes" if not top else
                f"La revisión se concentra en {leaders[0]} ({top} notas)" if len(leaders) == 1 else
                f"La revisión se reparte en {len(leaders)} criterios ({top} notas cada uno)")
    st.subheader(headline, help="Por criterio: notas con el dato faltante (ámbar, se resuelven revisando la ficha) y notas que "
                                "ese criterio descarta (gris). Una nota puede sumar en varios criterios.")
    if crits:
        show(stacked_bars([CRIT_COL[cid] for cid in crits], [("Falta el dato", [miss[cid] for cid in crits], "warn"),
                                                             ("Lo descarta", [against[cid] for cid in crits], "neutral")]))
    st.subheader(f"Avance de los avisos: {decided} de {len(notified)} decididos",
                 help="Una fila por médico con sus avisos: pendiente (sin abrir), visto, acepta evaluar o descartado. "
                      "Los tonos azules y morado indican lo que hizo el médico; no repiten el color del resultado del motor.")
    states = [("Pendiente", "pendiente", "pending"), ("Visto", "visto", "seen"), ("Acepta evaluar", "acepta evaluar", "accepted"),
              ("Descartado", "descartado", "discarded")]
    ndocs = sorted(notified["Médico"].unique())
    pv = notified.pivot_table(index="Médico", columns="Estado del aviso", values="Código", aggfunc="count", fill_value=0)
    pv = pv.reindex(index=ndocs, columns=[k for _, k, _ in states], fill_value=0)
    show(stacked_bars(ndocs, [(label, pv[key].tolist(), role) for label, key, role in states]))
    with st.expander("Ver avisos por médico como tabla"):
        st.dataframe(pv.rename(columns={k: label for label, k, _ in states}), use_container_width=True)

with st.expander("Trazabilidad de la ejecución"):
    st.write({k: manifest.get(k) for k in ("run_id", "timestamp_utc", "git_commit", "protocol_id", "protocol_version",
                                           "reference_date", "notes_processed", "processing_seconds")})
