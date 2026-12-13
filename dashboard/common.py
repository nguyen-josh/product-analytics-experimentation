"""Shared navigation, chart design and data access."""

from html import escape

import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics_lab.warehouse import DB, load

TEAL = "#087F76"
BLUE = "#456BB3"
ORANGE = "#C35729"
INK = "#153248"
PALETTE = [TEAL, BLUE, ORANGE, "#65789C", "#8A64A7", "#708C80"]


def setup():
    st.set_page_config(page_title="Commerce Lab", page_icon=":material/analytics:", layout="wide")
    st.html("""<style>
    .stMainBlockContainer{max-width:1450px;padding-top:3.0rem;padding-bottom:4rem;}
    h1{font-weight:730;letter-spacing:-.035em;line-height:1.17;}
    h3{letter-spacing:-.02em}
    .brand{display:flex;align-items:center;gap:11px;color:#113348;font-size:23px;
        font-weight:760;letter-spacing:-1px;margin:0 0 22px;}
    .brand:before{content:"";display:block;width:34px;height:34px;border-radius:10px;
        background:linear-gradient(white,white) 8px 17px / 4px 9px no-repeat,
        linear-gradient(white,white) 15px 8px / 4px 18px no-repeat,
        linear-gradient(white,white) 22px 12px / 4px 14px no-repeat,#087f76}
    .kicker{color:#42657a;letter-spacing:1.5px;font-weight:700;font-size:11px;text-transform:uppercase;}
    .source{display:inline-flex;align-items:center;gap:8px;border-radius:6px;
        padding:5px 10px;background:#e4f4ef;font-weight:650;font-size:13px;color:#086357;}
    .source.lab{background:#edf0fc;color:#405b9b;}
    .source.demo{background:#fcf0db;color:#90551d;}
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"]{gap:.42rem}
    [data-testid="stMetricValue"]{font-size:clamp(21px,2.2vw,34px);letter-spacing:-.04em;font-weight:650;}
    [data-testid="stMetricLabel"] p{font-weight:500;color:#476579;}
    [data-testid="stSidebar"] [data-testid="stPageLink"] p{font-weight:530;}
    [data-testid="stSidebar"] .kicker{padding:1rem 0 .2rem}
    .note{border-left:3px solid #087F76;padding:.78rem 1rem;color:#193F47;
        background:#eef8f6;font-size:.99rem;border-radius:0 7px 7px 0;}
    @media (max-width: 850px) {
        .stMainBlockContainer {padding-top:4.75rem}
        h1 {font-size:2rem;overflow-wrap:anywhere}
        .source {font-size:12px}
    }
    </style>""")


def heading(title: str, source: str, summary: str):
    kind = (
        "demo"
        if "Fixture" in source
        else ("lab" if "Synthetic" in source or "Planning" in source else "")
    )
    st.html(f'<span class="source {kind}">{escape(source)}</span>')
    st.title(title)
    st.caption(summary)


def note(message: str):
    st.html(f'<div class="note">{escape(message)}</div>')


def fmt(x, pattern: str = ".1%") -> str:
    return format(x, pattern) if x is not None and np.isfinite(x) else "—"


def plot(fig: go.Figure, height: int = 290, **kwargs):
    fig.update_layout(
        font=dict(family="Arial, sans-serif", size=13, color=INK),
        template="plotly_white",
        height=height,
        colorway=PALETTE,
        margin=dict(l=8, r=16, t=16, b=8),
        hoverlabel=dict(font_size=14),
        legend=dict(orientation="h", y=1.03, x=0, yanchor="bottom"),
        **kwargs,
    )
    fig.update_xaxes(showgrid=False, title=None, automargin=True)
    fig.update_yaxes(gridcolor="#e8eef2", title=None, zeroline=False, automargin=True)
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False, "responsive": True})


def intervals(df: pd.DataFrame, label: str, unit: str = "USD", height: int = 225):
    """Signed treatment contrasts with asymmetric confidence limits."""
    d = df.iloc[::-1]
    values = d.effect.astype(float)
    fig = go.Figure(
        go.Scatter(
            y=d[label],
            x=values,
            mode="markers",
            marker=dict(size=11, color=TEAL),
            error_x=dict(
                type="data",
                symmetric=False,
                array=d.high - values,
                arrayminus=values - d.low,
                color=TEAL,
                thickness=2.5,
                width=5,
            ),
            customdata=d[["low", "high"]].to_numpy(),
            hovertemplate="%{y}<br>%{x:+.3f}  [%{customdata[0]:.3f}, %{customdata[1]:.3f}]<extra></extra>",
        )
    )
    fig.add_vline(x=0, line_dash="dot", line_color="#849eaf")
    fig.update_xaxes(ticksuffix=" " + unit, rangemode="tozero", nticks=6)
    fig.update_yaxes(showgrid=False)
    plot(fig, height)


@st.cache_data(show_spinner="Reading local warehouse…", max_entries=2)
def snapshot(version: int):
    return load(DB)


def data():
    return snapshot(DB.stat().st_mtime_ns)


@st.cache_data(show_spinner=False, max_entries=2)
def audit_data(version: int):
    with duckdb.connect(str(DB), read_only=True) as con:
        return con.sql("from quality").df(), con.sql(
            "from ga4.products order by revenue desc nulls last limit 50"
        ).df()
