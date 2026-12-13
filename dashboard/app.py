"""Run from the repository root with python -m streamlit run dashboard/app.py."""

import streamlit as st

from analytics_lab.warehouse import DB
from dashboard import research, store
from dashboard.common import setup

setup()
groups = {
    "Product analytics": [
        (store.performance, "Performance", "space_dashboard"),
        (store.journey, "Customer journey", "filter_alt"),
        (store.cohorts, "Retention", "calendar_month"),
    ],
    "Experimentation": [
        (research.results, "Experiment results", "experiment"),
        (research.planning, "Power calculator", "calculate"),
        (research.lab, "Simulation lab", "science"),
    ],
    "Decisions": [(research.cases, "Case studies", "auto_stories")],
}
pages = {
    label: [
        st.Page(fn, title=title, icon=f":material/{icon}:", url_path=fn.__name__)
        for fn, title, icon in items
    ]
    for label, items in groups.items()
}
active = st.navigation(pages, position="hidden")
with st.sidebar:
    st.html("""<div class="brand"><svg width="34" height="34" viewBox="0 0 34 34">
    <rect width="34" height="34" rx="10" fill="#087F76"/>
    <path d="M9 23V17M17 23V8M25 23V13" stroke="white" stroke-width="4" stroke-linecap="round"/>
    </svg>Commerce Lab</div>""")
    for label, group in pages.items():
        st.html(f'<div class="kicker">{label}</div>')
        for page in group:
            st.page_link(page, width="stretch")
    st.divider()
if not DB.exists():
    st.info("Run make demo from the project root to create a local warehouse.")
    st.stop()
active.run()
