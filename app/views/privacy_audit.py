"""Privacidad y auditoría (coordinación): indicadores agregados, nunca valores personales."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import DB, JUNIT, OUTCOME, audit, page_header, read
from theme import show, stacked_bars, style_figure, tokens

page_header("Privacidad y auditoría", "Solo conteos agregados: esta pantalla nunca muestra datos personales")
P = read("privacy_report.json")
if P is None:
    st.info("Ejecuta el procesamiento para generar el informe de privacidad.")
    st.stop()
t = tokens()

total = sum(P["entities_redacted_by_type"].values())
c = st.columns(5)
c[0].metric("Notas evaluadas", P["notes_evaluated"])
c[1].metric("Notas con datos personales", P["notes_with_pii"])
c[2].metric("Datos personales ocultados", total)
c[3].metric("Citas literales válidas", f"{P['text_quotes_valid']}/{P['text_quotes']}")
c[4].metric("Fugas detectadas", P["total_leaks"],
            help="Valores personales o patrones de correo, teléfono o RUT en cualquier artefacto persistido")

if P["total_leaks"] == 0 and P.get("original_notes_found_in_outputs", 0) == 0:
    st.success("Estado de auditoría: sin fugas en los artefactos escaneados y sin notas originales persistidas.",
               icon=":material/verified_user:")
else:
    st.error("Estado de auditoría: se detectaron fugas. Revisar antes de compartir cualquier salida.", icon=":material/gpp_bad:")

left, right = st.columns(2, gap="large")
with left:
    names = {"NAME": "Nombre", "PHONE": "Teléfono", "EMAIL": "Correo", "RUT": "RUT"}
    items = sorted(((names.get(k, k), v) for k, v in P["entities_redacted_by_type"].items()), key=lambda x: -x[1])
    st.subheader(f"{total} datos personales ocultados antes de analizar",
                 help="Cantidad de datos personales reemplazados por marcadores fijos ([NOMBRE], [TELEFONO], [CORREO], [RUT]) "
                      "antes de cualquier extracción. Barra más larga = tipo más frecuente.")
    fig = go.Figure(go.Bar(x=[v for _, v in items], y=[k for k, _ in items], orientation="h",
                           marker=dict(color=t["blue"], cornerradius=4), text=[v for _, v in items], textposition="outside",
                           cliponaxis=False, textfont=dict(color=t["text"]), hovertemplate="%{y}: %{x}<extra></extra>"))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticksuffix="  ")
    show(style_figure(fig, 50 + 34 * max(len(items), 1)))
    st.caption("El paquete no trae RUT (verificado en la auditoría de datos); el detector igual se prueba con casos sintéticos.")
with right:
    scan = pd.DataFrame(P["leak_scan"]).T.rename(columns={"EMAIL": "Correo", "PHONE": "Teléfono", "RUT": "RUT",
                                                         "KNOWN_VALUES": "Valores conocidos"})
    st.subheader(f"{int(scan.values.sum())} fugas en {len(scan)} artefactos escaneados",
                 help="Una fila por archivo persistido, una columna por patrón buscado. Verde = 0 coincidencias; rojo = "
                      "fuga detectada que bloquea compartir la salida.")

    def cell(v: int) -> str:
        return (f"background-color:{t['ok_bg']};color:{t['ok_text']};text-align:center" if v == 0
                else f"background-color:{t['red_bg']};color:{t['red_text']};font-weight:700;text-align:center")

    st.dataframe(scan.style.map(cell), use_container_width=True)

st.subheader("Pruebas automatizadas")
GROUPS = (("Datos personales", ("pii", "privacy", "leak", "redact", "log_filter", "ca3", "persisted", "[p")),
          ("Citas literales", ("quote", "ca2", "literal")),
          ("Sin red ni servicios externos", ("network",)),
          ("Trazabilidad y registro", ("audit", "traceability")))
if JUNIT.exists():
    root = ET.parse(JUNIT).getroot()
    rows = []
    for label, keys in GROUPS:
        cases = [tc for tc in root.iter("testcase") if any(k in tc.get("name", "").lower() for k in keys)]
        failed = sum(1 for tc in cases if any(ch.tag in ("failure", "error") for ch in tc))
        rows.append((label, len(cases) - failed, failed))
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    stamp = suite.get("timestamp") if suite is not None else None
    ran = datetime.fromisoformat(stamp) if stamp else datetime.fromtimestamp(JUNIT.stat().st_mtime, tz=timezone.utc)
    when = (ran if ran.tzinfo else ran.astimezone()).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_tests = int(suite.get("tests")) if suite is not None else len(list(root.iter("testcase")))
    st.caption(f"Pruebas de privacidad y trazabilidad por grupo (verde = pasó, rojo = falló). Última ejecución registrada: "
               f"{when} · {n_tests} pruebas en total en el proyecto.")
    show(stacked_bars([r[0] for r in rows], [("Pasaron", [r[1] for r in rows], "ok"), ("Fallaron", [r[2] for r in rows], "red")]))
else:
    st.info("Genera el registro de pruebas con: `python -m pytest --junitxml=reports/junit.xml`")

st.subheader("Registro de auditoría de avisos",
             help="Registro solo de anexar: fecha, nota, resultado propuesto, estado del aviso y acción del médico. No se "
                  "guarda texto clínico ni texto libre.")
hist = audit.history(DB)
if hist:
    h = pd.DataFrame(hist)[["ts_utc", "nota_id", "paciente_id", "medico_id", "proposed_outcome", "event", "reason_code",
                            "protocol_version"]]
    h["ts_utc"] = h["ts_utc"].str[:16].str.replace("T", " ")
    h["event"] = h["event"].map(audit.ACTION_LABEL)
    h["proposed_outcome"] = h["proposed_outcome"].map(lambda x: OUTCOME[x]["label"])
    h["reason_code"] = h["reason_code"].map(lambda x: audit.REASONS.get(x) or "—")
    h = h.rename(columns={"ts_utc": "Fecha y hora (UTC)", "nota_id": "Nota", "paciente_id": "Código", "medico_id": "Médico",
                          "proposed_outcome": "Resultado propuesto", "event": "Acción", "reason_code": "Motivo",
                          "protocol_version": "Versión protocolo"})
    st.dataframe(h.style.map(lambda v: f"color:{t['muted']}" if v == "pendiente" else "font-weight:600", subset=["Acción"]),
                 hide_index=True, use_container_width=True, height=300)
else:
    st.info("Sin eventos registrados.")

with st.expander("Manifiesto de la ejecución (hashes de entradas y protocolo)"):
    st.json(read("run_manifest.json") or {})
