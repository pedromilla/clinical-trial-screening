"""ISEC — Streamlit entry point (navigation only). Run: streamlit run app/Home.py"""
from __future__ import annotations

import streamlit as st

from theme import chrome_css

st.set_page_config(page_title="ISEC · Preselección EST-01", page_icon=":material/clinical_notes:", layout="wide",
                   menu_items={"Get help": None, "Report a bug": None,
                               "About": "ISEC · Inteligencia para la Selección en Ensayos Clínicos. Preevaluación de notas "
                                        "clínicas ficticias para el estudio EST-01. Prototipo; la decisión es del médico."})
# The treating physician is the main user: «Mis pacientes» opens first (DEC-027). «Panel del estudio» keeps the
# executive summary, the baseline comparison and the privacy audit for coordination and evaluators.
pages = {
    "": [
        st.Page("views/physician.py", title="Mis pacientes", icon=":material/stethoscope:", default=True),
        st.Page("views/guide.py", title="Guía rápida", icon=":material/menu_book:"),
    ],
    "Panel del estudio": [
        st.Page("views/overview.py", title="Resumen ejecutivo", icon=":material/dashboard:"),
        st.Page("views/performance.py", title="Desempeño del modelo", icon=":material/query_stats:"),
        st.Page("views/privacy_audit.py", title="Privacidad y auditoría", icon=":material/shield:"),
    ],
}
page = st.navigation(pages, position="top")
# App bar with the project name in the institutional purple; on phones the doctor selector wraps.
st.html(chrome_css(section_active=page.title in {p.title for p in pages["Panel del estudio"]}))
page.run()
