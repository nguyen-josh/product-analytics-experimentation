"""Experiment and causal views, entirely separate from store filters."""

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analytics_lab.experiments import design, evaluate
from analytics_lab.power import plan_size, power
from analytics_lab.runs import analyze
from analytics_lab.simulation import SCENARIOS, simulate
from analytics_lab.targeting import targeting
from analytics_lab.validation import trial_grid

from .common import BLUE, ORANGE, TEAL, data, fmt, heading, intervals, note, plot

NAMES = {"Email campaign": "email", "Checkout form": "checkout", "Free shipping": "shipping"}


@st.cache_data(show_spinner="Running the seeded scenario…", max_entries=15)
def synthetic(name, cfg, fault="clean"):
    s = simulate(name, cfg, fault)
    return analyze(s, cfg, fault)


def experiment(name: str):
    if name == "email":
        labels, _, d = data()
        return dict(source=labels["hillstrom.raw"], **evaluate(d, design("email")))
    return synthetic(name, design(name))


def decision(r):
    if not r["decisions"]:
        st.warning(r["status"])
    for row in r["decisions"]:
        p = row["profit"]
        with st.container(border=True):
            st.markdown(f"**{row['arm']} · {row['recommendation']}**")
            st.write(f"Contribution per customer  **{p['effect']:+.3f} USD**")
            st.caption(
                f"Interval [{p['low']:+.3f}, {p['high']:+.3f}]  ·  Guardrail {row['guardrail'].lower()}"
            )


def results():
    selected = st.sidebar.selectbox("Experiment", NAMES)
    name = NAMES[selected]
    r = experiment(name)
    c = r["design"]
    trust = r["trust"]
    heading(selected, r["source"], "Hypothesis · " + c["hypothesis"])
    counts = trust["counts"]
    for col, title, val in zip(
        st.columns(4),
        ["Assigned customers", "Outcome window", "Allocation p-value", "Integrity review"],
        [
            f"{sum(counts.values()):,}",
            f"{c['window']} days",
            fmt(trust["srm_p"], ".3f"),
            "Flagged" if trust["issues"] else "No flags",
        ],
    ):
        col.metric(title, val, border=True)
    if trust["issues"]:
        st.error(" · ".join(trust["issues"]))
        return
    if not r["decisions"]:
        st.warning(r["status"])
        return
    table = pd.DataFrame(r["estimates"])
    primary = table[table.confirmatory].copy()
    left, right = st.columns([1.5, 1])
    with left.container(border=True):
        title = {
            "revenue": "Revenue per customer",
            "profit": "Contribution per visitor",
            "conversion": "Checkout completion",
        }[c["primary"]]
        st.subheader(title)
        units = "USD"
        if c["primary"] == "conversion":
            primary[["low", "high", "effect"]] *= 100
            units = "pp"
        st.caption(f"Change versus {c['control']} · {primary.confidence.iloc[0]:.1%} intervals")
        intervals(primary, "arm", units, 190)
        st.caption(
            "Holm correction for both primary comparisons. Secondary and direct creative contrasts are exploratory."
            if name == "email"
            else "One fixed-horizon primary comparison. Secondary outcomes are exploratory."
        )
    with right:
        decision(r)
    st.subheader("Effects and uncertainty")
    st.caption(
        "Absolute rate effects are fractions. Relative lift is undefined at a zero reference mean. Dollar metrics use USD."
    )
    show = table[
        [
            "metric",
            "arm",
            "reference",
            "control",
            "treatment",
            "effect",
            "low",
            "high",
            "relative",
            "p",
            "adjusted_p",
        ]
    ].copy()
    for key in ["p", "adjusted_p"]:
        show[key] = show[key].map(lambda v: fmt(v, ".3g"))
    show["relative"] = show.relative.map(lambda v: fmt(v, "+.1%"))
    show["metric"] = show.metric.str.replace("_", " ").str.title()
    st.dataframe(show.rename(columns=lambda x: x.replace("_", " ").title()), hide_index=True)
    st.caption(
        f"{c['population']}. Useful primary gain {c['minimum']:.3f}. Minimum lower contribution bound USD {c['profit_floor']:.2f}. Margin {c['margin']:.0%}, per-person cost USD {c['cost']:.2f}."
    )
    if name == "email":
        note(
            "Subscriber complaints and delivery status are unavailable. Preserve a holdout and measure fatigue before scaling."
        )
    else:
        st.caption(
            f"Guardrail · {c['guardrail']} with harm limit {c['guard_limit']}. Shipping subsidy per treated order USD {c['shipping']:.2f}."
        )
    with st.expander("Assignment and validity checks"):
        st.write(
            "The allocation test checks counts. Baseline differences and logging require independent review."
        )
        st.dataframe(
            pd.DataFrame(
                {
                    "assigned": counts,
                    "observed": trust["shares"],
                    "planned": dict(zip(counts, c["allocation"])),
                    "missing": trust["missing"],
                }
            )
        )
        st.write("Standardized mean differences versus control")
        st.dataframe(pd.DataFrame(trust["balance"]))
        if "checks" in r:
            st.json(r["checks"])
        st.json(c)
    if "cuped" in r:
        with st.expander("Revenue adjustment and subgroup exploration"):
            u = r["cuped"]
            st.write(f"Pre-period spend reduced pooled outcome variance by {fmt(u['reduction'])}.")
            st.dataframe(pd.DataFrame([u["raw"], u["adjusted"]], index=["Raw", "CUPED"]))
            st.write("Primary effect by preferred device, exploratory")
            st.dataframe(pd.DataFrame(r["exploratory"]).T)


def planning():
    heading(
        "Experiment design",
        "Planning · hypothetical inputs",
        "Plan a fixed horizon for two independent customer groups. Inputs describe the next experiment.",
    )
    binary = (
        st.radio("Metric", ["Conversion rate", "Continuous outcome"], horizontal=True)
        == "Conversion rate"
    )
    a, b = st.columns([1, 1.5])
    with a.container(border=True):
        first = st.number_input(
            "Baseline conversion (%)" if binary else "Customer-level standard deviation",
            min_value=0.01,
            max_value=99.98 if binary else 100000.0,
            value=15.0 if binary else 20.0,
        )
        delta = st.number_input(
            "Absolute MDE (percentage points)" if binary else "Absolute MDE (outcome units)",
            min_value=0.01,
            max_value=99.0 if binary else 100000.0,
            value=3.0 if binary else 1.0,
        )
        params = {"baseline": first / 100} if binary else {"sd": first}
        if binary:
            st.caption(
                f"This corresponds to a {delta / first:.1%} relative lift, from {first:.2f}% to {first + delta:.2f}%."
            )
            delta /= 100
        target = st.slider("Target power (%)", 60, 99, 80) / 100
        params["alpha"] = st.select_slider(
            "Two-sided significance level", options=[0.01, 0.025, 0.05, 0.1], value=0.05
        )
        params["share"] = st.slider("Treatment allocation (%)", 10, 90, 50, 5) / 100
        traffic = st.number_input("Eligible customers per day", min_value=1, value=1000)
    with b:
        try:
            size = plan_size(delta, target=target, traffic=traffic, **params)
        except ValueError as exc:
            st.warning(str(exc))
            return
        c, d = st.columns(2)
        c.metric("Required assignments", f"{size['total']:,}", border=True)
        d.metric("Enrollment", f"{size['days']:,} days", border=True)
        with st.container(border=True):
            st.subheader("Power by total sample size")
            x = np.unique(
                np.linspace(max(4, size["total"] // 25), size["total"] * 2, 70).astype(int)
            )
            fig = go.Figure(
                go.Scatter(
                    x=x,
                    y=[power(int(i), delta, **params) for i in x],
                    line=dict(color=TEAL, width=3),
                )
            )
            fig.add_hline(y=target, line_dash="dot", line_color=BLUE)
            fig.add_vline(x=size["total"], line_dash="dot", line_color=BLUE)
            fig.update_yaxes(range=[0, 1.05], tickformat=".0%")
            plot(fig, 290)
            note(
                f"{size['control']:,} control and {size['treatment']:,} treatment. Allow the full outcome window after enrollment ends."
            )
        st.caption(
            "Normal approximation with independent people and stable traffic. Rare events and heavy tails need simulation checks. Repeated testing increases false positives."
        )


@st.cache_data(show_spinner="Calibrating 60 trials per scenario…")
def quick_grid():
    return trial_grid(60)


def lab():
    heading(
        "Statistical simulation lab",
        "Synthetic · repeated assignments",
        "Compare observed error and power against a known target, then inspect a single faulty experiment.",
    )
    location = Path("reports/validation.csv")
    grid = pd.read_csv(location) if location.exists() else quick_grid()
    rates = grid[grid.metric == "Conversion"].set_index("scenario")
    for col, key, title, field in zip(
        st.columns(4),
        ["A/A", "planned", "SRM", "lost purchases"],
        ["False positives", "Planned power", "Mismatch detection", "False positives with loss"],
        ["rejection", "rejection", "srm_detection", "rejection"],
    ):
        col.metric(title, fmt(rates.at[key, field], ".2%"), border=True)
    st.caption(
        f"{int(grid.runs.iloc[0]):,} runs per design · 5% significance · 95% Wilson intervals show uncertainty in rejection rates. Run make validate to refresh the full grid."
    )
    choice = st.radio("Outcome", ["Conversion", "Revenue"], horizontal=True)
    m = grid[grid.metric.str.lower().str.endswith(choice.lower())].copy()
    with st.container(border=True):
        st.subheader("How often did we reject zero effect?")
        fig = go.Figure()
        for key, g in m.groupby("metric", sort=False):
            fig.add_trace(
                go.Bar(
                    x=g.scenario,
                    y=g.rejection,
                    name=key,
                    error_y=dict(
                        type="data",
                        symmetric=False,
                        array=g.rejection_high - g.rejection,
                        arrayminus=g.rejection - g.rejection_low,
                        thickness=1.25,
                    ),
                )
            )
        fig.add_hline(y=0.05, line_dash="dot", line_color=ORANGE)
        fig.update_yaxes(tickformat=".0%", range=[0, 1.08])
        plot(fig, 330)
    st.caption(
        "A/A, SRM, confounded assignment and lost purchases have zero true lift. Broken scenarios bypass the integrity gate here to expose bias. Other bars show power."
    )
    st.dataframe(
        m[
            [
                "scenario",
                "metric",
                "n",
                "baseline",
                "lift",
                "log_sd",
                "strength",
                "truth",
                "mean",
                "bias",
                "bias_se",
                "rmse",
                "coverage",
                "width",
                "reduction",
                "nominal",
            ]
        ],
        hide_index=True,
    )
    st.caption(
        "Reduction is the change in estimator variance relative to the raw comparison. The nominal column gives the analytical benchmark for raw conversion."
    )
    st.subheader("Inspect an experiment")
    scenario = st.selectbox("Checkout scenario", SCENARIOS)
    r = synthetic("checkout", {**design("checkout"), "customers": 5000}, scenario)
    if r["trust"]["issues"]:
        st.warning("Decision blocked · " + " · ".join(r["trust"]["issues"]))
    else:
        decision(r)
    with st.expander("See diagnostic evidence"):
        st.json(r["trust"])
        st.json(r["checks"])
    path = Path("reports/recovery.csv")
    if path.exists():
        st.subheader("Recovery against the behavioral model")
        st.caption(
            "The oracle is accessed after estimation. A point on the diagonal exactly matches its conditional expected effect."
        )
        z = pd.read_csv(path)
        z = z[z.metric == choice.lower()]
        fig = px.scatter(
            z, x="expected", y="estimate", color="cuped", hover_data=["run", "realized", "covered"]
        )
        fig.add_trace(
            go.Scatter(
                x=[z.expected.min(), z.expected.max()],
                y=[z.expected.min(), z.expected.max()],
                name="Truth",
                line_color=ORANGE,
            )
        )
        plot(fig)
        st.caption(
            "Horizontal axis · expected effect. Vertical axis · estimated effect. Each run has its own latent population."
        )


@st.cache_data(show_spinner="Fitting on the training sample…", max_entries=2)
def policy(d):
    return targeting(d)


def cases():
    heading(
        "Causal case studies",
        "Decision review · sources labeled below",
        "Separate descriptive signals, randomized effects and the value of a targeting policy.",
    )
    title = st.radio("Case", ["Checkout", "Email", "Shipping", "Personalization"], horizontal=True)
    if title != "Personalization":
        name = {"Checkout": "checkout", "Email": "email", "Shipping": "shipping"}[title]
        r = experiment(name)
        st.subheader(r["source"])
        if title == "Checkout":
            st.caption(
                "The historical store motivates the question only. The treatment effect comes entirely from a synthetic test."
            )
        st.write("Hypothesis · " + r["design"]["hypothesis"])
        decision(r)
        if "exploratory" in r:
            h = pd.DataFrame(r["exploratory"]).T.reset_index(names="segment")
            st.write("Exploratory primary effects by preferred device")
            if name == "checkout":
                h[["effect", "low", "high"]] *= 100
            intervals(h, "segment", "pp" if name == "checkout" else "USD")
        if name == "shipping" and Path("reports/sensitivity.csv").exists():
            s = pd.read_csv("reports/sensitivity.csv")
            a, b = st.columns(2)
            lift = a.select_slider("Checkout response", options=sorted(s.lift.unique()), value=0.06)
            extra = b.select_slider(
                "Additional return probability", options=sorted(s.return_lift.unique()), value=0.01
            )
            subset = s[(s.lift == lift) & (s.return_lift == extra)]
            st.write("Incremental contribution per visitor by shipping cost and margin")
            plot(px.line(subset, x="shipping", y="effect", color="margin", markers=True))
        st.markdown(
            f"[Read the published case study](https://github.com/nguyen-josh/product-analytics-experimentation/blob/main/case_studies/{name}.md)"
        )
        return
    labels, _, d = data()
    st.subheader(labels["hillstrom.raw"])
    if experiment("email")["trust"]["issues"]:
        st.warning(
            "Review the assignment and outcome diagnostics before fitting a targeting policy."
        )
        return
    p = policy(d)
    st.caption(
        f"{p['model']} T-learner · {p['sizes'][0]:,} training / {p['sizes'][1]:,} validation / {p['sizes'][2]:,} evaluation · cost USD {p['cost']:.2f} · margin {p['margin']:.0%}"
    )
    note(p["recommendation"] + ".")
    frame = pd.DataFrame(p["policies"])
    st.subheader("Incremental contribution versus no email")
    intervals(frame.iloc[1:], "policy", height=260)
    st.caption(
        "Pointwise 95% intervals on paired inverse-probability scores per eligible customer. The evaluation split is smaller than the full campaign."
    )
    st.dataframe(frame.drop(columns="mix"), hide_index=True)
    st.subheader("Revenue uplift by share contacted")
    g = pd.DataFrame(p["curves"])
    fig = go.Figure()
    for color, (rule, group) in zip([TEAL, BLUE], g.groupby("rule")):
        fig.add_trace(go.Scatter(x=group.fraction, y=group.gain, name=rule, line_color=color))
        fig.add_trace(
            go.Scatter(
                x=group.fraction,
                y=group.random_gain,
                name="Random · " + rule,
                line=dict(color=color, dash="dot"),
            )
        )
    fig.update_xaxes(tickformat=".0%")
    fig.update_yaxes(tickprefix="$")
    plot(fig, 320)
    st.caption(
        "Rank held-out customers by predicted gain from each creative. Dotted lines show random ordering. Scores do not identify individual causal effects."
    )
    with st.expander("Training-only segments and evaluation contrasts"):
        st.dataframe(pd.DataFrame(p["training_segments"]), hide_index=True)
        st.write("Personalization minus alternative")
        st.dataframe(pd.DataFrame(p["contrasts"]).T)
