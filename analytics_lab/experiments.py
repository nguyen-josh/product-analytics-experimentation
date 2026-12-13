"""Customer-level intention-to-treat reports, including trust and economics."""

import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

from .inference import compare, holm, srm

BINARY = {"conversion", "visit"}


def design(name: str) -> dict:
    with Path("config/experiments.toml").open("rb") as f:
        return tomllib.load(f)[name]


def diagnostics(d: pd.DataFrame, plan: dict) -> dict:
    """Keep structural and logging issues separate from descriptive balance."""
    arms = [plan["control"], *plan["treatments"]]
    counts = d.arm.value_counts().reindex(arms, fill_value=0)
    issues = []
    if d.uid.isna().any() or d.uid.duplicated().any():
        issues.append("Missing or repeated customer key")
    if (d.groupby("uid").arm.nunique() > 1).any():
        issues.append("Conflicting assignments")
    if (~d.arm.isin(arms)).any() or (counts < 2).any():
        issues.append("Invalid or insufficient experiment arms")
    p = srm(counts, plan["allocation"]) if counts.sum() else 0.0
    if p < 0.001:
        issues.append("Sample ratio mismatch")
    metrics = [m for m in [plan["primary"], *plan["secondary"]] if m not in ("aov", "return_rate")]
    if "profit" in d:
        metrics += ["profit", "orders", "returns"]
    miss = d[metrics].isna().any(axis=1)
    if miss.any() or not np.isfinite(d[metrics].to_numpy()).all():
        issues.append("Missing or nonfinite outcomes")
    for col in set(metrics) & BINARY:
        if not d[col].isin([0, 1]).all():
            issues.append(f"Invalid binary outcome {col}")
    if "first_time" in d:
        invalid = (d.first_time < d.assigned_at) | (
            d.last_time >= d.assigned_at + pd.Timedelta(days=plan["window"])
        )
        if invalid.any() or d[["first_time", "last_time", "assigned_at"]].isna().any().any():
            issues.append("Outcome outside assigned window")
        if (d.exposed != d.arm).any():
            issues.append("Assignment and exposure disagree")
        if (d.logged_orders != d.orders).any():
            issues.append("Purchase logs disagree with order ledger")
    if "logged_orders" in d:
        mismatch = (d.logged_orders != d.orders).groupby(d.arm).mean().to_dict()
    else:
        mismatch = None
    imbalance = {}
    for arm in arms[1:]:
        x = d.loc[d.arm == plan["control"], plan["baseline"]]
        y = d.loc[d.arm == arm, plan["baseline"]]
        spread = np.sqrt((x.var() + y.var()) / 2)
        gap = y.mean() - x.mean()
        imbalance[arm] = (
            (gap / spread.where(spread != 0))
            .where(spread != 0, np.where(gap == 0, 0, np.inf))
            .to_dict()
        )
    if d[plan["baseline"]].isna().any().any():
        issues.append("Missing baseline information")
    if any(abs(v) > 0.25 for row in imbalance.values() for v in row.values()):
        issues.append("Large baseline gap, review assignment mechanism")
    return dict(
        counts=counts.to_dict(),
        shares=(counts / max(1, len(d))).to_dict(),
        srm_p=p,
        missing=miss.groupby(d.arm).mean().to_dict(),
        balance=imbalance,
        logging_disagreement=mismatch,
        issues=issues,
    )


def ratio_sample(d: pd.DataFrame, metric: str) -> np.ndarray:
    """Customer influence values for a ratio of totals, including nonbuyers."""
    n = d.orders.mean()
    if n == 0:
        raise ValueError("No orders to estimate ratio")
    num = d.revenue if metric == "aov" else d.returns
    ratio = num.mean() / n
    return (ratio + (num - ratio * d.orders) / n).to_numpy()


def decide(primary: dict, econ: dict, guardrail: str, plan: dict) -> str:
    """Apply a fixed decision rule after integrity checks."""
    if econ["high"] < 0 or primary["high"] < plan["minimum"] or guardrail == "harm":
        return "Do not launch"
    if guardrail == "uncertain":
        return "Iterate and retest"
    if primary["adjusted_p"] > plan["alpha"] or primary["low"] <= 0:
        return "Run a new confirmatory test"
    if primary["effect"] < plan["minimum"] or econ["low"] < plan["profit_floor"]:
        return "Iterate and retest"
    if guardrail == "Unavailable":
        return "Pilot with a holdout"
    return "Launch in stages"


def evaluate(d: pd.DataFrame, plan: dict) -> dict:
    """Return the same report for CLI, cases and dashboard. Fail closed on bad data."""
    trust = diagnostics(d, plan)
    out = dict(design=plan, trust=trust, estimates=[], decisions=[], status="Complete")
    if trust["issues"]:
        out["status"] = "Investigate data quality"
        return out
    control = plan["control"]
    arms = plan["treatments"]
    pairs = [(control, arm) for arm in arms]
    if len(arms) == 2:
        pairs.append(tuple(arms))
    primary = []
    for ref, arm in pairs:
        x, y = d[d.arm == ref], d[d.arm == arm]
        for metric in [plan["primary"], *plan["secondary"]]:
            confirm = metric == plan["primary"] and ref == control
            alpha = plan["alpha"] / (len(arms) if confirm else 1)
            ratio = metric in ("aov", "return_rate")
            if ratio and min(x.orders.sum(), y.orders.sum()) == 0:
                out["status"] = "Insufficient orders to assess safety"
                return out
            a, b = (
                (ratio_sample(x, metric), ratio_sample(y, metric))
                if ratio
                else (x[metric], y[metric])
            )
            est = compare(a, b, metric in BINARY, alpha).row()
            est.update(
                metric=metric,
                reference=ref,
                arm=arm,
                confirmatory=confirm,
                confidence=1 - alpha,
                adjusted_p=None,
            )
            out["estimates"].append(est)
            if confirm:
                primary.append(est)
    for est, adj in zip(primary, holm([e["p"] for e in primary])):
        est["adjusted_p"] = adj
        effects = {
            e["metric"]: e
            for e in out["estimates"]
            if e["arm"] == est["arm"] and e["reference"] == control
        }
        if "profit" in effects:
            econ = {k: effects["profit"][k] for k in ("effect", "low", "high")}
        else:
            econ = {k: est[k] * plan["margin"] - plan["cost"] for k in ("effect", "low", "high")}
        guard = "Unavailable"
        if "guardrail" in plan:
            effect = effects[plan["guardrail"]]
            limit = plan["guard_limit"]
            low, high = effect["low"], effect["high"]
            if plan["guardrail"] == "aov":
                low, high = -high, -low
            guard = "harm" if low > limit else ("uncertain" if high > limit else "pass")
        out["decisions"].append(
            dict(
                arm=est["arm"],
                profit=econ,
                revenue=effects["revenue"]["effect"],
                guardrail=guard,
                recommendation=decide(est, econ, guard, plan),
            )
        )
    return out
