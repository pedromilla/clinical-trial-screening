"""Pantalla 1 — Resumen ejecutivo: ¿qué está pasando y dónde se concentra la revisión?"""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from common import OUTCOME, page_header, read, require_outputs, short_names, worklist_frame

page_header("Resumen ejecutivo", "Estudio ficticio EST-01 · diabetes mellitus tipo 2 (CIE-10 E11)")
A = require_outputs()
manifest = read("run_manifest.json") or {}
df = worklist_frame(A)
n = len(A)
counts = df["_outcome"].value_counts().to_dict()
review = counts.get("revisar", 0)

c = st.columns(5)
c[0].metric("Notas procesadas", n)
c[1].metric("Posibles candidatos", counts.get("posible_candidato", 0))
c[2].metric("Por revisar", review)
c[3].metric("No candidatos (preliminar)", counts.get("no_candidato", 0))
c[4].metric("Notas sin datos pendientes", f"{(n - review) / n:.0%}", help="Notas cuyo resultado preliminar no depende de un dato faltante. Todas requieren revisión médica antes de decidir.")

names = short_names()
pending_counts = {cid: 0 for cid in names}
for a in A:
    if a["outcome"] == "revisar":
        for cid in a["pending"]:
            pending_counts[cid] += 1
items = sorted(((names[k], v) for k, v in pending_counts.items() if v), key=lambda x: x[1])

left, right = st.columns(2, gap="large")
with left:
    if not items:
        headline = "No hay criterios pendientes"
    elif len(items) > 1 and items[-1][1] == items[-2][1]:
        tied = [k for k, v in items if v == items[-1][1]]
        headline = f"La revisión se reparte en {len(tied)} criterios ({items[-1][1]} notas cada uno)"
    else:
        headline = f"La revisión se concentra en: {items[-1][0]} ({items[-1][1]} notas)"
    st.subheader(headline)
    st.caption("Notas en «Revisar» con cada criterio sin información (una nota puede sumar en varios)")
    if items:
        fig = go.Figure(go.Bar(x=[v for _, v in items], y=[k for k, _ in items], orientation="h",
                               marker=dict(color="#257de0", cornerradius=4), text=[v for _, v in items],
                               textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x} notas<extra></extra>"))
        fig.update_layout(height=60 + 44 * len(items), margin=dict(l=0, r=30, t=10, b=10), xaxis=dict(visible=False),
                          yaxis=dict(title=None), plot_bgcolor="white", bargap=0.35)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.success("No hay criterios pendientes.")

with right:
    cand = counts.get("posible_candidato", 0)
    st.subheader(f"{cand + review} de {n} notas llegan al médico tratante")
    st.caption(f"{cand} posibles candidatos y {review} por revisar generan aviso; los no candidatos quedan para auditoría")
    order = ["no_candidato", "revisar", "posible_candidato"]
    fig = go.Figure(go.Bar(x=[counts.get(o, 0) for o in order], y=[OUTCOME[o]["label"] for o in order], orientation="h",
                           marker=dict(color=[OUTCOME[o]["color"] for o in order], cornerradius=4),
                           text=[f"{counts.get(o, 0)} ({counts.get(o, 0) / n:.0%})" for o in order], textposition="outside",
                           cliponaxis=False, hovertemplate="%{y}: %{x}<extra></extra>"))
    fig.update_layout(height=200, margin=dict(l=0, r=60, t=10, b=10), xaxis=dict(visible=False),
                      plot_bgcolor="white", bargap=0.35)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

st.subheader("Avisos al médico tratante")
notified = df[df["_outcome"].isin(["posible_candidato", "revisar"])]
by_doc = notified.pivot_table(index="Médico", columns="Estado del aviso", values="Código", aggfunc="count", fill_value=0)
st.caption("Solo se avisa de posibles candidatos y casos por revisar. Estados: pendiente, visto, acepta evaluar, descartado.")
st.dataframe(by_doc, use_container_width=True)

with st.expander("Trazabilidad de la ejecución"):
    st.write({k: manifest.get(k) for k in ("run_id", "timestamp_utc", "git_commit", "protocol_id", "protocol_version",
                                           "reference_date", "notes_processed", "processing_seconds")})
