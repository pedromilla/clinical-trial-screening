"""Pantalla 5 — Privacidad y auditoría: indicadores agregados, nunca valores personales."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from common import DB, JUNIT, OUTCOME, audit, page_header, read

page_header("Privacidad y auditoría", "Solo conteos agregados: esta pantalla nunca muestra datos personales")
P = read("privacy_report.json")
if P is None:
    st.info("Ejecuta el procesamiento para generar el informe de privacidad.")
    st.stop()

total = sum(P["entities_redacted_by_type"].values())
c = st.columns(5)
c[0].metric("Notas evaluadas", P["notes_evaluated"])
c[1].metric("Notas con datos personales", P["notes_with_pii"])
c[2].metric("Datos personales ocultados", total)
c[3].metric("Citas literales válidas", f"{P['text_quotes_valid']}/{P['text_quotes']}")
c[4].metric("Fugas detectadas", P["total_leaks"], help="Valores personales o patrones de correo, teléfono o RUT en cualquier artefacto persistido")

if P["total_leaks"] == 0 and P.get("original_notes_found_in_outputs", 0) == 0:
    st.success("Estado de auditoría: sin fugas en los artefactos escaneados y sin notas originales persistidas.", icon=":material/verified_user:")
else:
    st.error("Estado de auditoría: se detectaron fugas. Revisar antes de compartir cualquier salida.", icon=":material/gpp_bad:")

left, right = st.columns(2, gap="large")
with left:
    st.subheader("Datos ocultados por tipo")
    names = {"NAME": "Nombre", "PHONE": "Teléfono", "EMAIL": "Correo", "RUT": "RUT"}
    items = sorted(((names.get(k, k), v) for k, v in P["entities_redacted_by_type"].items()), key=lambda x: x[1])
    fig = go.Figure(go.Bar(x=[v for _, v in items], y=[k for k, _ in items], orientation="h", marker=dict(color="#257de0", cornerradius=4),
                           text=[v for _, v in items], textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x}<extra></extra>"))
    fig.update_layout(height=60 + 44 * max(len(items), 1), margin=dict(l=0, r=30, t=10, b=10), xaxis=dict(visible=False), plot_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.caption("El paquete no trae RUT (verificado en la auditoría de datos); el detector igual se prueba con casos sintéticos.")
with right:
    st.subheader("Escaneo de fugas por artefacto")
    scan = pd.DataFrame(P["leak_scan"]).T.rename(columns={"EMAIL": "Correo", "PHONE": "Teléfono", "RUT": "RUT", "KNOWN_VALUES": "Valores conocidos"})
    st.dataframe(scan, use_container_width=True)

st.subheader("Pruebas automatizadas")
junit = JUNIT
GROUPS = (("Datos personales (detección, redacción, fugas, logs)", ("pii", "privacy", "leak", "redact", "log_filter", "ca3", "persisted", "[p")),
          ("Citas literales y sin datos personales", ("quote", "ca2", "literal")),
          ("Sin llamadas de red ni servicios externos", ("network",)),
          ("Trazabilidad y registro append-only", ("audit", "traceability")))
if junit.exists():
    root = ET.parse(junit).getroot()
    rows = []
    for label, keys in GROUPS:
        cases = [tc for tc in root.iter("testcase") if any(k in tc.get("name", "").lower() for k in keys)]
        failed = sum(1 for tc in cases if any(ch.tag in ("failure", "error") for ch in tc))
        rows.append({"Grupo de pruebas": label, "Pasaron": f"{len(cases) - failed}/{len(cases)}",
                     "Estado": "✔ todas pasaron" if cases and not failed else ("✖ hay fallas" if failed else "– sin pruebas")})
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    stamp = suite.get("timestamp") if suite is not None else None
    ran = datetime.fromisoformat(stamp) if stamp else datetime.fromtimestamp(junit.stat().st_mtime, tz=timezone.utc)
    when = (ran if ran.tzinfo else ran.astimezone()).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total = int(suite.get("tests")) if suite is not None else len(list(root.iter("testcase")))
    st.caption(f"Última ejecución registrada: {when} · {total} pruebas en total en el proyecto.")
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
else:
    st.info("Genera el registro de pruebas con: `python -m pytest --junitxml=reports/junit.xml`")

st.subheader("Registro de auditoría de avisos")
st.caption("Fecha, nota, resultado propuesto, estado del aviso y acción del médico. No se guarda texto clínico ni texto libre.")
hist = audit.history(DB)
if hist:
    h = pd.DataFrame(hist)[["ts_utc", "nota_id", "paciente_id", "medico_id", "proposed_outcome", "event", "reason_code", "protocol_version"]]
    h["ts_utc"] = h["ts_utc"].str[:16].str.replace("T", " ")
    h["event"] = h["event"].map(audit.ACTION_LABEL)
    h["proposed_outcome"] = h["proposed_outcome"].map(lambda x: OUTCOME[x]["label"])
    h["reason_code"] = h["reason_code"].map(lambda x: audit.REASONS.get(x) or "—")
    st.dataframe(h.rename(columns={"ts_utc": "Fecha y hora (UTC)", "nota_id": "Nota", "paciente_id": "Código", "medico_id": "Médico",
                                   "proposed_outcome": "Resultado propuesto", "event": "Acción", "reason_code": "Motivo",
                                   "protocol_version": "Versión protocolo"}), hide_index=True, use_container_width=True, height=300)
else:
    st.info("Sin eventos registrados.")

with st.expander("Manifiesto de la ejecución (hashes de entradas y protocolo)"):
    st.json(read("run_manifest.json") or {})
