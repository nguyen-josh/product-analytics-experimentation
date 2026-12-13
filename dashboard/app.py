"""Streamlit entry point. Run with python -m streamlit run dashboard/app.py."""

import pandas as pd
import plotly.express as px
import streamlit as st

from analytics_lab.experiments import design, evaluate
from analytics_lab.product import breakdown, funnel, kpis, retention
from analytics_lab.warehouse import DB, load

st.set_page_config(page_title="Commerce Lab", layout="wide")
if not DB.exists():
    st.info("Run make demo from the project root to create the local warehouse.")
    st.stop()


@st.cache_data(show_spinner=False)
def data(version: int):
    return load()


labels, s, d = data(DB.stat().st_mtime_ns)
page = st.sidebar.radio("Commerce Lab", ["Performance", "Journey", "Retention", "Experiments"])
st.title(page)
if page == "Experiments":
    st.caption(labels["hillstrom.raw"])
    r = evaluate(d, design("email"))
    st.write(r["design"]["hypothesis"])
    st.write(r["trust"])
    st.dataframe(pd.DataFrame(r["estimates"]))
    st.write(r["decisions"])
else:
    st.caption(labels["ga4.raw"])
    if page == "Performance":
        k = kpis(s)
        for col, name in zip(st.columns(4), ["users", "sessions", "orders", "revenue"]):
            col.metric(name.title(), f"{k[name]:,.0f}")
        st.plotly_chart(px.line(breakdown(s, "day"), x="day", y="revenue"))
    elif page == "Journey":
        st.dataframe(funnel(s, "published" in labels["ga4.raw"]))
    else:
        st.plotly_chart(px.imshow(retention(s)[0], aspect="auto"))
