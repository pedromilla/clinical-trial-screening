"""Pantalla 4 — Desempeño: ¿el asistente es más seguro que la regla simple y dónde se equivoca?"""
from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import OUTCOME, REPORTS, display_names, page_header, read

page_header("Desempeño del modelo", "30 notas etiquetadas · comparación con una regla simple de palabras clave")
ev = read("evaluation.json")
if ev is None:
    st.info("No hay evaluación: el paquete no trae etiquetas o no se ejecutó el procesamiento.")
    st.stop()
S, B = ev["system"], ev["baseline"]
SYS, BASE = "#257de0", "#f47230"  # categorical slots 1–2 (validated palette)


def dec(x: float, sign: str = "") -> str:
    """Two decimals with a decimal comma (es-CL)."""
    return f"{x:{sign}.2f}".replace(".", ",")


def ci(pair: list[float]) -> str:
    return f"{dec(pair[0])}–{dec(pair[1])}"

st.subheader(f"Candidatos descartados por error: asistente {S['false_discards_of_candidates']} de {S['candidates']} · "
             f"regla simple {B['false_discards_of_candidates']} de {B['candidates']}")
st.caption("Métrica principal: un candidato descartado nunca llega al médico (error irreversible). "
           f"Contrapeso: el asistente envía a revisión {S['review_rate']:.0%} de las notas; la regla, {B['review_rate']:.0%}.")

c = st.columns(4)
c[0].metric("Candidatos no descartados", f"{S['non_discard_recall']:.0%}", f"{(S['non_discard_recall'] - B['non_discard_recall']) * 100:+.0f} pp vs regla",
            help=f"IC 95 % Wilson: asistente {ci(S['non_discard_recall_ci95'])}; regla {ci(B['non_discard_recall_ci95'])}")
c[1].metric("Exactitud (accuracy)", dec(S['accuracy']), f"{dec(S['accuracy'] - B['accuracy'], '+')} vs regla",
            help=f"IC 95 % Wilson: asistente {ci(S['accuracy_ci95'])}; regla {ci(B['accuracy_ci95'])}")
c[2].metric("Macro-F1 (promedio de las 3 clases)", dec(S['macro_f1']), f"{dec(S['macro_f1'] - B['macro_f1'], '+')} vs regla")
c[3].metric("Notas enviadas a revisión", f"{S['review_rate']:.0%}", f"{(S['review_rate'] - B['review_rate']) * 100:+.0f} pp vs regla",
            delta_color="off", help="Contrapeso: más bajo significa menos carga para el médico, pero la regla lo logra aceptando notas no elegibles")
st.info("n = 30, con notas muy plantilladas: estas cifras describen este paquete y **no** se generalizan. "
        "Los intervalos de Wilson 95 % (en la ayuda de cada indicador) muestran la incertidumbre.", icon=":material/science:")

st.subheader(f"El asistente no descarta candidatos; la regla pierde {B['false_discards_of_candidates']} de {B['candidates']}")
st.caption("Métricas donde más alto es mejor. La tasa de revisión (más bajo = menos carga) se muestra aparte, arriba.")
metrics = [("Candidatos no descartados", "non_discard_recall"), ("Candidatos reconocidos como tales", "strict_candidate_recall"),
           ("Exactitud", "accuracy"), ("Macro-F1", "macro_f1")]
fig = go.Figure()
for name, data, color in (("Asistente", S, SYS), ("Regla de palabras clave", B, BASE)):
    vals = [data[k] for _, k in metrics]
    fig.add_bar(name=name, y=[m for m, _ in metrics], x=vals, orientation="h", marker=dict(color=color, cornerradius=4),
                text=[f"{v:.0%}" for v in vals], textposition="outside", cliponaxis=False,
                hovertemplate=f"{name} · %{{y}}: %{{x:.0%}}<extra></extra>")
fig.update_layout(barmode="group", height=320, margin=dict(l=0, r=40, t=30, b=10), plot_bgcolor="white", bargap=0.3, bargroupgap=0.1,
                  xaxis=dict(range=[0, 1.12], showgrid=True, gridcolor="#eeeeee", tickformat=".0%"), yaxis=dict(autorange="reversed"),
                  legend=dict(orientation="h", y=1.08, x=0))
st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

st.subheader("Matrices de confusión")
labels = ["Posible candidato", "Revisar", "No candidato"]


def heat(cm, title):
    z = cm["rows_true_cols_pred"]
    f = go.Figure(go.Heatmap(z=z, x=labels, y=labels, colorscale=[[0, "#f4f8fd"], [1, "#1b64be"]], showscale=False,
                             text=z, texttemplate="%{text}", textfont=dict(size=16),
                             hovertemplate="Real %{y} → predicho %{x}: %{z}<extra></extra>"))
    f.update_layout(title=title, height=320, margin=dict(l=0, r=0, t=40, b=0), xaxis=dict(title="Predicho", side="bottom"),
                    yaxis=dict(title="Etiqueta", autorange="reversed"))
    return f


m1, m2 = st.columns(2)
m1.plotly_chart(heat(S["confusion_matrix"], "Asistente"), use_container_width=True, config={"displayModeBar": False})
m2.plotly_chart(heat(B["confusion_matrix"], "Regla de palabras clave"), use_container_width=True, config={"displayModeBar": False})

st.subheader("Métricas por clase")
rows = []
for name, data in (("Asistente", S), ("Regla", B)):
    for cls, v in data["per_class"].items():
        rows.append({"Modelo": name, "Clase": OUTCOME[cls]["label"], "Precisión": v["precision"], "Recall": v["recall"],
                     "F1": v["f1"], "Notas con esa etiqueta": v["support"]})
st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

st.subheader("Acuerdo por criterio (asistente vs etiqueta)")
dn = display_names()
pc = pd.DataFrame([{"Criterio": dn[k], "Acuerdo": round(v["agreement"] * 100), "Discrepancias": len(v["mismatches"]),
                    "Notas con discrepancia": ", ".join(m["nota_id"] for m in v["mismatches"]) or "—"}
                   for k, v in ev["per_criterion"].items()])
st.dataframe(pc, hide_index=True, use_container_width=True, column_config={"Acuerdo": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d %%")})

st.subheader("Errores")
e1, e2 = st.columns(2)
with e1:
    st.markdown("**Asistente en las 30 notas etiquetadas**")
    if ev["errors"]:
        er = pd.DataFrame(ev["errors"])[["nota_id", "expected", "predicted", "severity"]]
        for col in ("expected", "predicted"):
            er[col] = er[col].map(lambda x: OUTCOME[x]["label"])
        st.dataframe(er.rename(columns={"nota_id": "Nota", "expected": "Etiqueta", "predicted": "Asistente", "severity": "Gravedad"}),
                     hide_index=True)
    else:
        st.success("Sin discrepancias en este paquete. Ver abajo los fallos encontrados con sondas sintéticas.")
with e2:
    st.markdown("**Regla de palabras clave**")
    be = pd.DataFrame(ev["baseline_errors"])
    if not be.empty:
        be["Tipo"] = be.apply(lambda r: "Falso descarte" if r.expected == "posible_candidato" and r.predicted == "no_candidato"
                              else "Falso candidato" if r.predicted == "posible_candidato" else "Otro", axis=1)
        for col in ("expected", "predicted"):
            be[col] = be[col].map(lambda x: OUTCOME[x]["label"])
        be = be.drop(columns=[c for c in be.columns if c not in ("nota_id", "expected", "predicted", "Tipo")])
        st.dataframe(be.rename(columns={"nota_id": "Nota", "expected": "Etiqueta", "predicted": "Regla"}), hide_index=True)

probes = {}
for label in ("v1", "v1.1"):
    p = REPORTS / f"ood_probes_{label}.json"
    if p.exists():
        probes[label] = {r["id"]: r for r in json.loads(p.read_text(encoding="utf-8"))}
if probes:
    st.subheader("Sondas sintéticas fuera de vocabulario (no son datos del paquete)")
    st.caption("Redacciones realistas no usadas al construir las reglas. Revelan los fallos reales del asistente.")
    ids = sorted(next(iter(probes.values())))
    table = []
    for pid in ids:
        harm = {"exclusion_omitida": "Exclusión omitida", "falso_descarte": "Descarte erróneo", "fuga_pii": "Fuga de datos personales",
                "revision_innecesaria": "Revisión innecesaria"}
        row = {"Sonda": pid, "Riesgo evaluado": harm.get(next(iter(probes.values()))[pid]["harm"], "Otro")}
        for label, data in probes.items():
            r = data[pid]
            failed = ", ".join(f"{k}={v['got']}" for k, v in r["checks"].items() if not v["ok"])
            row[label] = "✔ correcto" if r["ok"] else f"✖ {failed or 'dato personal persistido'}"
        table.append(row)
    st.dataframe(pd.DataFrame(table), hide_index=True, use_container_width=True)
