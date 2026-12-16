"""ISEC — Streamlit entry point (navigation only). Run: streamlit run app/Home.py"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="ISEC · Preselección EST-01", page_icon=":material/clinical_notes:", layout="wide")

pages = {
    "Coordinación del estudio": [
        st.Page("views/overview.py", title="Resumen ejecutivo", icon=":material/dashboard:", default=True),
        st.Page("views/performance.py", title="Desempeño del modelo", icon=":material/query_stats:"),
        st.Page("views/privacy_audit.py", title="Privacidad y auditoría", icon=":material/shield:"),
    ],
    "Médico tratante": [
        st.Page("views/worklist.py", title="Lista de trabajo", icon=":material/checklist:"),
        st.Page("views/assessment.py", title="Ficha de preevaluación", icon=":material/assignment:"),
    ],
}
st.navigation(pages).run()
