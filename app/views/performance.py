"""Desempeño del modelo (coordinación): ¿el asistente es más seguro que la regla simple y dónde se equivoca?"""
from __future__ import annotations

import html
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import OUTCOME, REPORTS, display_names, page_header, read
from theme import FONT_STACK, ink, show, style_figure, tokens

page_header("Desempeño del modelo", "30 notas etiquetadas · comparación con una regla simple de palabras clave (baseline)")
ev = read("evaluation.json")
if ev is None:
    st.info("No hay evaluación: el paquete no trae etiquetas o no se ejecutó el procesamiento.")
    st.stop()
S, B = ev["system"], ev["baseline"]
t = tokens()
MODELS = (("Asistente", S, "blue"), ("Regla de palabras clave", B, "purple"))  # series colors: blue = assistant, purple = rule


def dec(x: float, sign: str = "") -> str:
    """Two decimals with a decimal comma (es-CL)."""
    return f"{x:{sign}.2f}".replace(".", ",")


def ci(pair: list[float]) -> str:
    return f"{dec(pair[0])}–{dec(pair[1])}"


def pct(x: float) -> str:
    return f"{x * 100:.0f} %"


def units(name: str, data: dict, role: str) -> str:
    """One square per labeled candidate: series color if it reaches the physician, red with ✖ if discarded by mistake."""
    lost, total = data["false_discards_of_candidates"], data["candidates"]
    cells = "".join(
        f"<span title='{'Descartado por error' if i < lost else 'Llega al médico'}' style='width:26px;height:26px;"
        f"border-radius:4px;display:inline-flex;align-items:center;justify-content:center;font-weight:700;"
        f"background:{t['red'] if i < lost else t[role]};color:{ink(t['red'])}'>{'✖' if i < lost else ''}</span>"
        for i in range(total))
    return (f"<div style='display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:6px 0'>"
            f"<div style='width:170px;font-weight:600'>{html.escape(name)}</div>"
            f"<div role='img' aria-label='{html.escape(name)}: {lost} de {total} candidatos descartados por error' "
            f"style='display:flex;gap:3px'>{cells}</div>"
            f"<div style='color:{t['muted']}'><b style='color:{t['text']}'>{lost}</b> de {total} perdidos</div></div>")


def dumbbell(rows: list[tuple[str, str]], height: int, legend: bool) -> go.Figure:
    """One row per metric: assistant (blue) and rule (purple) dots joined by a neutral line; value labels outside."""
    fig = go.Figure()
    names = [m for m, _ in rows]
    for name, key in rows:
        fig.add_scatter(x=[B[key], S[key]], y=[name, name], mode="lines", line=dict(color=t["border"], width=6),
                        hoverinfo="skip", showlegend=False)
    for label, data, role in MODELS:
        vals = [data[k] for _, k in rows]
        ahead = [data[k] >= (S if data is B else B)[k] for _, k in rows]
        fig.add_scatter(x=vals, y=names, mode="markers+text", name=label,
                        marker=dict(size=16, color=t[role], line=dict(color=t["bg"], width=2)),
                        text=[pct(v) if data is S or v != S[k] else "" for v, (_, k) in zip(vals, rows)], textposition=["middle right" if a else "middle left" for a in ahead],
                        textfont=dict(color=t["text"], family=FONT_STACK, size=14),
                        hovertemplate=f"{label} · %{{y}}: %{{x:.0%}}<extra></extra>")
    ticks = [0, 0.25, 0.5, 0.75, 1]
    fig.update_xaxes(range=[-0.12, 1.16], tickvals=ticks, ticktext=[pct(v) for v in ticks], showgrid=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticksuffix="  ")
    return style_figure(fig, height, legend=legend)


# ------------------------------------------------------------------ headline: the irreversible error, one square per candidate
st.subheader(f"Candidatos descartados por error: asistente {S['false_discards_of_candidates']} de {S['candidates']} · "
             f"regla simple {B['false_discards_of_candidates']} de {B['candidates']}",
             help="Métrica principal. Cada cuadrado es un candidato real según la etiqueta. Rojo con ✖ = el modelo lo descartó "
                  "y nunca habría llegado al médico (error irreversible).")
st.markdown(units("Asistente", S, "blue") + units("Regla de palabras clave", B, "purple"), unsafe_allow_html=True)

c = st.columns(4)
c[0].metric("Candidatos no descartados", pct(S["non_discard_recall"]),
            f"{(S['non_discard_recall'] - B['non_discard_recall']) * 100:+.0f} pp vs regla",
            help=f"IC 95 % Wilson: asistente {ci(S['non_discard_recall_ci95'])}; regla {ci(B['non_discard_recall_ci95'])}")
c[1].metric("Exactitud (accuracy)", dec(S["accuracy"]), f"{dec(S['accuracy'] - B['accuracy'], '+')} vs regla",
            help=f"IC 95 % Wilson: asistente {ci(S['accuracy_ci95'])}; regla {ci(B['accuracy_ci95'])}")
c[2].metric("Macro-F1 (promedio de las 3 clases)", dec(S["macro_f1"]), f"{dec(S['macro_f1'] - B['macro_f1'], '+')} vs regla")
c[3].metric("Notas enviadas a revisión", pct(S["review_rate"]), f"{(S['review_rate'] - B['review_rate']) * 100:+.0f} pp vs regla",
            delta_color="off", help="Contrapeso: más bajo significa menos carga para el médico, pero la regla lo logra aceptando "
                                    "notas no elegibles")
st.info("n = 30, con notas muy plantilladas: estas cifras describen este paquete y **no** se generalizan. "
        "Los intervalos de Wilson 95 % (en la ayuda de cada indicador) muestran la incertidumbre.", icon=":material/science:")

left, right = st.columns([1.15, 1], gap="large")
with left:
    metrics = [("Candidatos no descartados", "non_discard_recall"), ("Candidatos reconocidos", "strict_candidate_recall"),
               ("Exactitud", "accuracy"), ("Macro-F1", "macro_f1")]
    wins = sum(S[k] > B[k] for _, k in metrics)
    st.subheader(f"El asistente supera a la regla en {wins} de {len(metrics)} métricas de calidad",
                 help="Cada fila es una métrica (más a la derecha es mejor). Punto azul = asistente; punto morado = regla. "
                      "La línea gris es la distancia entre ambos. Debajo, el contrapeso, donde más bajo es mejor.")
    show(dumbbell(metrics, 280, legend=True))
    st.caption("Contrapeso: notas enviadas a revisión (más a la izquierda = menos carga para el médico)")
    show(dumbbell([("Notas a revisión", "review_rate")], 90, legend=False))

with right:
    st.subheader("Dónde se equivoca cada modelo",
                 help="Filas: etiqueta real; columnas: lo que predijo el modelo. La diagonal son aciertos; más oscuro = más notas. "
                      "El recuadro rojo marca el error más grave: un posible candidato descartado.")
    labels = ["Posible candidato", "Revisar", "No candidato"]

    def heat(cm: dict) -> go.Figure:
        z = cm["rows_true_cols_pred"]
        top = max(max(r) for r in z) or 1
        seq = t["seq"]
        scale = [[i / (len(seq) - 1), col] for i, col in enumerate(seq)]
        f = go.Figure(go.Heatmap(z=z, x=labels, y=labels, colorscale=scale, zmin=0, zmax=top, showscale=False, xgap=2, ygap=2,
                                 hovertemplate="Real %{y} → predicho %{x}: %{z} notas<extra></extra>"))
        for i, row in enumerate(z):
            for j, v in enumerate(row):
                fill = seq[round(v / top * (len(seq) - 1))]
                f.add_annotation(x=labels[j], y=labels[i], text=f"<b>{v}</b>", showarrow=False,
                                 font=dict(color=ink(fill), size=16, family=FONT_STACK))
        f.add_shape(type="rect", x0=1.5, x1=2.5, y0=-0.5, y1=0.5, line=dict(color=t["red"], width=3))
        f.update_xaxes(title=dict(text="Predicho", font=dict(color=t["muted"])), side="top", showgrid=False)
        f.update_yaxes(title=dict(text="Etiqueta", font=dict(color=t["muted"])), autorange="reversed", showgrid=False)
        return style_figure(f, 240).update_layout(margin=dict(l=0, r=8, t=64, b=4))

    for label, data, _ in MODELS:
        st.markdown(f"**{label}**")
        show(heat(data["confusion_matrix"]))

st.subheader("Métricas por clase", help="Precisión: de lo que el modelo puso en esa clase, cuánto era correcto. Recall: de las "
                                        "notas de esa clase, cuántas encontró. F1: equilibrio de ambas. Barra llena = 100 %.")
rows = []
for name, data, _ in MODELS:
    for cls, v in data["per_class"].items():
        rows.append({"Modelo": name, "Clase": OUTCOME[cls]["label"], "Precisión": round(v["precision"] * 100),
                     "Recall": round(v["recall"] * 100), "F1": round(v["f1"] * 100), "Notas con esa etiqueta": v["support"]})
bars = {k: st.column_config.ProgressColumn(k, min_value=0, max_value=100, format="%d %%") for k in ("Precisión", "Recall", "F1")}
st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, column_config=bars)

dn = display_names()
full = sum(1 for v in ev["per_criterion"].values() if v["agreement"] == 1)
st.subheader(f"Acuerdo por criterio: {full} de {len(ev['per_criterion'])} al 100 %",
             help="Para cada criterio, porcentaje de notas en que el estado del asistente coincide con la etiqueta.")
pc = pd.DataFrame([{"Criterio": dn[k], "Acuerdo": round(v["agreement"] * 100), "Discrepancias": len(v["mismatches"]),
                    "Notas con discrepancia": ", ".join(m["nota_id"] for m in v["mismatches"]) or "—"}
                   for k, v in ev["per_criterion"].items()])
st.dataframe(pc, hide_index=True, use_container_width=True,
             column_config={"Acuerdo": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d %%")})

st.subheader("Errores", help="Notas del conjunto etiquetado en que cada modelo no coincide con la etiqueta. Falso descarte "
                             "(en rojo) = candidato perdido; falso candidato = exclusión que no detectó.")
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
        be = be[["nota_id", "expected", "predicted", "Tipo"]].rename(columns={"nota_id": "Nota", "expected": "Etiqueta",
                                                                              "predicted": "Regla"})
        st.dataframe(be.style.map(lambda v: f"color:{t['red_text']};font-weight:600" if v == "Falso descarte" else "",
                                  subset=["Tipo"]), hide_index=True)

probes = {}
for label in ("v1", "v1.1"):
    p = REPORTS / f"ood_probes_{label}.json"
    if p.exists():
        probes[label] = {r["id"]: r for r in json.loads(p.read_text(encoding="utf-8"))}
if probes:
    last = list(probes)[-1]
    ok = sum(r["ok"] for r in probes[last].values())
    st.subheader(f"Sondas sintéticas fuera de vocabulario: {ok} de {len(probes[last])} correctas en {last}",
                 help="Redacciones realistas no usadas al construir las reglas; no son datos del paquete. ✔ correcto, ✖ falla "
                      "con el valor obtenido. Revelan los fallos reales del asistente.")
    harm = {"exclusion_omitida": "Exclusión omitida", "falso_descarte": "Descarte erróneo", "fuga_pii": "Fuga de datos personales",
            "revision_innecesaria": "Revisión innecesaria"}
    table = []
    for pid in sorted(probes[last]):
        row = {"Sonda": pid, "Riesgo evaluado": harm.get(probes[last][pid]["harm"], "Otro")}
        for label, data in probes.items():
            r = data[pid]
            failed = ", ".join(f"{k}={v['got']}" for k, v in r["checks"].items() if not v["ok"])
            row[label] = "✔ correcto" if r["ok"] else f"✖ {failed or 'dato personal persistido'}"
        table.append(row)

    def mark(v: str) -> str:
        return f"color:{t['ok_text']}" if v.startswith("✔") else f"color:{t['red_text']};font-weight:600"

    st.dataframe(pd.DataFrame(table).style.map(mark, subset=list(probes)), hide_index=True, use_container_width=True)
