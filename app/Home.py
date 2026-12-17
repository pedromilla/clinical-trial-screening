"""ISEC — Streamlit entry point (navigation only). Run: streamlit run app/Home.py"""
from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="ISEC · Preselección EST-01", page_icon=":material/clinical_notes:", layout="wide",
                   menu_items={"Get help": None, "Report a bug": None,
                               "About": "ISEC · preevaluación de notas clínicas ficticias para el estudio EST-01. Prototipo; la decisión es del médico."})
# Less top padding; on phones the doctor selector wraps instead of overflowing.
st.html("<style>[data-testid='stMainBlockContainer']{padding-top:2.75rem}"
        "@media (max-width:640px){[data-testid='stButtonGroup']>div{flex-wrap:wrap;row-gap:4px}}</style>")

# The treating physician is the main user: «Mis pacientes» opens first (DEC-027). Coordination pages keep the
# executive summary, the baseline comparison and the privacy audit.
pages = {
    "": [
        st.Page("views/physician.py", title="Mis pacientes", icon=":material/stethoscope:", default=True),
        st.Page("views/guide.py", title="Guía rápida", icon=":material/menu_book:"),
    ],
    "Coordinación del estudio": [
        st.Page("views/overview.py", title="Resumen ejecutivo", icon=":material/dashboard:"),
        st.Page("views/performance.py", title="Desempeño del modelo", icon=":material/query_stats:"),
        st.Page("views/privacy_audit.py", title="Privacidad y auditoría", icon=":material/shield:"),
    ],
}
st.navigation(pages, position="top").run()
