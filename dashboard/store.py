"""Descriptive screens. Only these pages share session-level filters."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analytics_lab.product import breakdown, friction, funnel, kpis, ratio, retention
from analytics_lab.warehouse import DB

from .common import BLUE, ORANGE, TEAL, audit_data, data, fmt, heading, note, plot


def filtered(title: str, subtitle: str):
    labels, s, _ = data()
    label = labels["ga4.raw"]
    heading(title, label, subtitle)
    first, last = s.day.min().date(), s.day.max().date()
    cols = st.columns([1.55, 1, 1, 1])
    window = cols[0].date_input("Session dates", (first, last), min_value=first, max_value=last)
    for col, key, name in zip(
        cols[1:], ["device", "medium", "audience"], ["Device", "First touch", "Visitor type"]
    ):
        selection = col.selectbox(name, ["All"] + sorted(s[key].dropna().unique()))
        if selection != "All":
            s = s[s[key] == selection]
    if len(window) != 2:
        st.info("Select an end date to complete the window.")
        st.stop()
    start, end = map(pd.Timestamp, window)
    current = s[s.day.between(start, end)]
    if current.empty:
        st.info("There are no sessions in this slice. Broaden a filter.")
        st.stop()
    prior_start = start - (end - start) - pd.Timedelta(days=1)
    previous = s[(s.day >= prior_start) & (s.day < start)] if prior_start.date() >= first else None
    return current, previous, "published" in label


def performance():
    s, prev, long = filtered(
        "Store performance",
        "Explore recorded demand, customer activity and changes in revenue by segment.",
    )
    k = kpis(s)
    prior = kpis(prev) if prev is not None and not prev.empty else {}
    for col, key, name, pattern in zip(
        st.columns(4),
        ["revenue", "users", "conversion", "sessions_per_user"],
        ["Recorded revenue", "Active users", "User conversion", "Sessions per user"],
        [",.0f", ",.0f", ".2%", ".2f"],
    ):
        delta = f"{k[key] / prior[key] - 1:+.1%}" if prior.get(key) else None
        col.metric(
            name, ("$" if key == "revenue" else "") + fmt(k[key], pattern), delta, border=True
        )
    if prior:
        st.caption(
            "Relative change versus the preceding equal-length window with the same filters."
        )
    else:
        st.caption("Select a shorter range with a complete preceding period to compare KPIs.")
    left, right = st.columns([1.7, 1])
    with left.container(border=True):
        st.subheader("Demand over time")
        a, b = st.columns([1.2, 1])
        metric = a.selectbox(
            "Trend",
            ["Revenue", "Users", "Conversion", "Sessions", "Orders", "Views"],
            label_visibility="collapsed",
        ).lower()
        freq = b.radio(
            "Interval", ["Daily", "Weekly"], horizontal=True, label_visibility="collapsed"
        )
        by = "day" if freq == "Daily" else "week"
        g = breakdown(s, by)
        fig = go.Figure(
            go.Scatter(
                x=g[by],
                y=g[metric],
                mode="lines" if len(g) > 1 else "markers",
                line=dict(color=TEAL, width=2.6),
                fill="tozeroy",
                fillcolor="rgba(8,127,118,.08)",
            )
        )
        fig.update_yaxes(
            rangemode="tozero",
            tickprefix="$" if metric == "revenue" else "",
            tickformat=".1%" if metric == "conversion" else ",.0f",
        )
        fig.update_xaxes(tickformat="%b %d", nticks=6)
        plot(fig, 255)
    with right.container(border=True):
        st.subheader("Revenue mix")
        by = st.selectbox(
            "Group",
            ["device", "medium", "audience"],
            format_func=lambda v: {
                "device": "Device",
                "medium": "First touch",
                "audience": "Visitor type",
            }[v],
            label_visibility="collapsed",
        )
        grouped = breakdown(s, by).sort_values("revenue")
        fig = px.bar(grouped, x="revenue", y=by, orientation="h", text_auto="$.3s")
        fig.update_traces(marker_color=BLUE, textposition="auto")
        fig.update_xaxes(tickprefix="$", tickformat="~s", nticks=4)
        fig.update_yaxes(showgrid=False)
        plot(fig, 255)
    gaps = ((s.orders > 0) & (s.revenue == 0)).sum()
    if gaps:
        note(
            f"{gaps:,} sessions have orders but zero recorded revenue. Reconcile order logs before treating a sales dip as lost demand."
        )
    st.subheader("Segment economics")
    display = grouped[
        [by, "users", "sessions", "conversion", "orders", "revenue", "rpu", "aov"]
    ].copy()
    if prior:
        back = breakdown(prev, by).set_index(by).revenue
        # Retain segments that disappeared entirely during the current period.
        display = display.set_index(by).reindex(
            display[by].tolist() + list(back.index.difference(display[by]))
        )
        for key in ["revenue", "users", "sessions", "orders"]:
            display[key] = display[key].fillna(0)
        display["revenue change"] = display.revenue.sub(back, fill_value=0)
        display = display.reset_index()
    for key in ["users", "sessions", "orders"]:
        display[key] = display[key].map(lambda v: fmt(v, ",.0f"))
    display["conversion"] = display.conversion.map(lambda v: fmt(v, ".2%"))
    for key in ["revenue", "rpu", "aov", "revenue change"]:
        if key in display:
            display[key] = display[key].map(
                lambda v: "$" + fmt(v, ",.2f") if np.isfinite(v) else "—"
            )
    st.dataframe(
        display.iloc[::-1].rename(
            columns=lambda x: x.title() if x not in ["aov", "rpu"] else x.upper()
        ),
        hide_index=True,
    )
    st.caption(
        "RPU is revenue per active user. AOV is revenue per order. Users may appear in multiple segments. Views count "
        + ("page views." if long else "product view events.")
    )
    checks, items = audit_data(DB.stat().st_mtime_ns)
    with st.expander("Products and quality checks · full source, independent of session filters"):
        st.write("Top 50 products by recorded item revenue")
        st.dataframe(items, hide_index=True)
        st.caption(
            "Views and adds count "
            + ("sessions per item." if long else "item rows on matching events.")
        )
        st.dataframe(checks, hide_index=True)


def journey():
    s, _, long = filtered(
        "Customer journey",
        "A closed funnel counts each qualifying session once at each step. Later events cannot repair an earlier missing step.",
    )
    f = funnel(s, long)
    total, carts, starts, paid = f.sessions.iloc[[0, 2, 3, -1]]
    for col, name, val in zip(
        st.columns(4),
        ["Session starts", "Path conversion", "Cart abandonment", "Checkout abandonment"],
        [
            f"{total:,}",
            fmt(ratio(paid, total), ".2%"),
            fmt(1 - ratio(paid, carts)),
            fmt(1 - ratio(paid, starts)),
        ],
    ):
        col.metric(name, val, border=True)
    if total == 0:
        st.info("No recorded starts in this segment. The closed funnel is undefined.")
        return
    loss = f.iloc[1:].dropna(subset=["drop"])
    worst = loss.loc[loss["drop"].idxmax()]
    note(
        f"Largest proportional loss at {worst.step.lower()} · {int(worst.lost):,} sessions ({worst['drop']:.1%}) did not advance. Check event coverage before changing the product."
    )
    left, right = st.columns([1.5, 1])
    with left.container(border=True):
        st.subheader("Progression from the prior step")
        fig = go.Figure(
            go.Bar(
                x=f.advance.fillna(0).iloc[1:],
                y=f.step.iloc[1:],
                orientation="h",
                marker_color=[ORANGE if name == worst.step else TEAL for name in f.step.iloc[1:]],
                text=[fmt(v) for v in f.advance.iloc[1:]],
                textposition="outside",
                cliponaxis=False,
            )
        )
        fig.update_xaxes(range=[0, 1.19], tickformat=".0%", tickvals=[0, 0.25, 0.50, 0.75, 1.0])
        fig.update_yaxes(autorange="reversed", showgrid=False)
        plot(fig, 270)
    with right.container(border=True):
        st.subheader("Sessions by stage")
        stages = f[["step", "sessions", "lost"]].copy()
        for key in ["sessions", "lost"]:
            stages[key] = stages[key].map(lambda value: fmt(value, ",.0f"))
        st.dataframe(stages.rename(columns=str.title), hide_index=True)
    st.caption(
        (f"{len(s) - total:,} sessions without a recorded start. " if long else "")
        + f"{int((s.purchased & (s.stage < len(f))).sum()):,} purchasing sessions fell outside the complete path. "
        + (
            "This extract requires shipping and payment details."
            if long
            else "The first keyed event opens a session. Steps require strictly increasing timestamps."
        )
    )
    st.subheader("Where do visitors leave?")
    dim = st.radio(
        "Breakdown",
        ["device", "medium", "audience", "week"],
        horizontal=True,
        format_func=str.title,
    )
    seg = friction(s, long, dim)
    if dim == "week":
        chart = px.line(seg, x="week", y=["cart_abandonment", "checkout_abandonment"])
        chart.update_yaxes(tickformat=".0%")
        plot(chart)
    st.dataframe(seg, hide_index=True)


def cohorts():
    labels, s, _ = data()
    heading(
        "Retention & cohorts",
        labels["ga4.raw"],
        "Cohorts start in the first observed calendar week. Anonymous visitors may have shopped before this window.",
    )
    rates, summary = retention(s)
    k = kpis(s)
    for col, name, value in zip(
        st.columns(4),
        ["Returning sessions", "Repeat buyer rate", "Orders per user", "Revenue per payer"],
        [
            fmt(k["returning_session_share"]),
            fmt(k["repeat_rate"]),
            fmt(k["orders_per_user"], ".3f"),
            "$" + fmt(k["revenue_per_payer"], ",.2f"),
        ],
    ):
        col.metric(name, value, border=True)
    st.subheader("Weekly activity after first observation")
    st.caption(
        "Week 0 is the entry week. Blank cells lack a full follow-up week. The first cohort may cover a partial week. No adjustment for late acquisition or gaps in tracking."
    )
    if len(rates.columns) < 2:
        st.info("At least two calendar weeks are needed for follow-up.")
        return
    h = rates.iloc[:, 1:]
    fig = go.Figure(
        go.Heatmap(
            z=h.to_numpy(),
            y=h.index.strftime("%b %d").tolist(),
            x=[f"W{i}" for i in h],
            text=h.map(lambda x: fmt(x) if np.isfinite(x) else "").to_numpy(),
            texttemplate="%{text}",
            hoverongaps=False,
            colorscale=["#f0f7f7", "#8ccfc0", "#06736f"],
            hovertemplate="%{y} · %{x}<br>Active %{z:.2%}<extra></extra>",
            zmin=0,
            showscale=False,
        )
    )
    fig.update_yaxes(autorange="reversed", type="category", showgrid=False)
    fig.update_xaxes(side="top")
    plot(fig, max(260, 30 * len(h) + 46))
    st.subheader("Weighted retention by week")
    active = h.mul(summary.users, axis=0).sum() / h.notna().mul(
        summary.users, axis=0
    ).sum().replace(0, np.nan)
    fig = go.Figure(go.Scatter(x=h.columns, y=active, mode="lines+markers", line_color=BLUE))
    fig.update_yaxes(tickformat=".1%", rangemode="tozero")
    fig.update_xaxes(dtick=1, tickprefix="W")
    plot(fig, 215)
    st.caption(
        "The eligible mix changes at each age. Older cohorts have had more time to spend and repurchase."
    )
    st.dataframe(summary.reset_index(), hide_index=True)
