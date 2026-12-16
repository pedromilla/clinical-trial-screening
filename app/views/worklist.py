"""Pantalla 2 — Lista de trabajo: qué paciente mirar primero y qué falta."""
from __future__ import annotations

import streamlit as st

from common import OUTCOME, page_header, require_outputs, worklist_frame

page_header("Lista de trabajo", "Ordenada: posibles candidatos, luego casos por revisar con menos datos pendientes")
A = require_outputs()
df = worklist_frame(A)

f1, f2, f3, f4 = st.columns([2, 2, 2, 2])
outcomes = f1.multiselect("Resultado", [o["label"] for o in OUTCOME.values()],
                          default=[OUTCOME["posible_candidato"]["label"], OUTCOME["revisar"]["label"]], placeholder="Todos")
doctors = f2.multiselect("Médico", sorted(df["Médico"].unique()), placeholder="Todos")
states = f3.multiselect("Estado del aviso", sorted(df["Estado del aviso"].unique()), placeholder="Todos")
query = f4.text_input("Buscar código", placeholder="PAC-3…").strip().upper()

view = df[df["Resultado"].isin(outcomes)] if outcomes else df
if doctors:
    view = view[view["Médico"].isin(doctors)]
if states:
    view = view[view["Estado del aviso"].isin(states)]
if query:
    view = view[view["Código"].str.contains(query, regex=False)]

st.caption(f"{len(view)} de {len(df)} notas. Selecciona una fila para abrir su ficha.")
cols = ["Código", "Resultado", "Prioridad", "Pendiente de revisión", "Motivo de descarte", "Estado del aviso", "Médico"]
event = st.dataframe(view[cols], use_container_width=True, hide_index=True, on_select="rerun", selection_mode="single-row",
                     height=min(38 + 35 * max(len(view), 1), 640))
if event.selection.rows:
    st.session_state["selected_nota"] = view.iloc[event.selection.rows[0]]["_nota"]
    st.switch_page("views/assessment.py")
if view.empty:
    st.info("No hay notas con estos filtros.")
