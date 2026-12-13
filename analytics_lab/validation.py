"""Repeated fixed-horizon experiments with explicit population benchmarks."""

import numpy as np
import pandas as pd

from .experiments import design
from .inference import compare, cuped, srm, wilson
from .power import plan_size, power
from .simulation import simulate


def summarize(records: list[tuple], truth: float) -> dict:
    """Monte Carlo uncertainty comes from independent runs, not customers."""
    frame = pd.DataFrame(records, columns=["estimate", "low", "high", "p", "srm"])
    error = frame.estimate - truth
    r = len(frame)
    reject = (frame.p < 0.05).mean()
    cover = ((frame.low <= truth) & (frame.high >= truth)).mean()
    return dict(
        runs=r,
        truth=truth,
        mean=frame.estimate.mean(),
        bias=error.mean(),
        bias_se=error.std() / np.sqrt(r),
        rmse=np.sqrt(np.mean(error**2)),
        variance=frame.estimate.var(),
        width=(frame.high - frame.low).mean(),
        rejection=reject,
        rejection_se=np.sqrt(reject * (1 - reject) / r),
        rejection_low=wilson(reject, r, 1.96)[0],
        rejection_high=wilson(reject, r, 1.96)[1],
        coverage=cover,
        coverage_se=np.sqrt(cover * (1 - cover) / r),
        srm_detection=(frame.srm < 0.001).mean(),
    )


def trial_grid(reps: int = 400, seed: int = 703) -> pd.DataFrame:
    """Independent Bernoulli customers and zero-inflated skewed revenue.

    Deliberately broken rows are unguarded stress tests. Production reports stop
    before decisions when those issues are detected.
    """
    if reps < 2:
        raise ValueError("At least two trials are required")
    rng = np.random.default_rng(seed)
    planned = plan_size(0.03, baseline=0.15)["total"]
    specs = [
        ("A/A", 2500, 0.15, 0.0, 0.75, 0.8),
        ("small", 1000, 0.15, 0.03, 0.75, 0.8),
        ("planned", planned, 0.15, 0.03, 0.75, 0.8),
        ("large", 8000, 0.15, 0.03, 0.75, 0.8),
        ("low baseline", 2500, 0.08, 0.03, 0.75, 0.8),
        ("higher lift", 2500, 0.15, 0.06, 0.75, 0.8),
        ("weak history", 2500, 0.15, 0.03, 0.75, 0.0),
        ("strong history", 2500, 0.15, 0.03, 0.75, 1.0),
        ("heavy tail", 2500, 0.15, 0.03, 1.6, 0.8),
        ("SRM", 2500, 0.15, 0.0, 0.75, 0.8),
        ("confounded", 2500, 0.15, 0.0, 0.75, 0.8),
        ("lost purchases", 2500, 0.15, 0.0, 0.75, 0.8),
    ]
    rows = []
    for label, n, p, delta, sigma, strength in specs:
        records = {
            key: [] for key in ["Conversion", "CUPED conversion", "Revenue", "CUPED revenue"]
        }
        for _ in range(reps):
            risk = rng.choice([-1.0, 1.0], n)
            hist = strength * risk + np.sqrt(1 - strength**2) * rng.normal(size=n)
            prob = 0.5
            if label == "SRM":
                prob = 0.60
            if label == "confounded":
                prob = 0.5 + 0.24 * risk
            t = rng.random(n) < prob
            buy = rng.random(n) < (p + 0.85 * p * risk + delta * t)
            if label == "lost purchases":
                buy &= ~(t & (rng.random(n) < 0.25))
            y = buy.astype(float)
            revenue = y * rng.lognormal(np.log(75) - sigma * sigma / 2, sigma, n)
            mismatch = srm([(~t).sum(), t.sum()], [0.5, 0.5])
            for key, values in zip(
                records, [y, cuped(y, hist)[0], revenue, cuped(revenue, hist)[0]]
            ):
                e = compare(values[~t], values[t], key == "Conversion")
                records[key].append((e.effect, e.low, e.high, e.p, mismatch))
        for key, trials in records.items():
            truth = delta * (75 if "revenue" in key.lower() else 1)
            theory = (
                power(n, delta, baseline=p)
                if key == "Conversion" and label not in ("confounded", "lost purchases")
                else np.nan
            )
            rows.append(
                dict(
                    scenario=label,
                    n=n,
                    baseline=p,
                    lift=delta,
                    log_sd=sigma,
                    strength=strength,
                    metric=key,
                    nominal=theory,
                    **summarize(trials, truth),
                )
            )
    df = pd.DataFrame(rows)
    df["reduction"] = 0.0
    for metric in ["conversion", "revenue"]:
        raw = df.loc[df.metric == metric.title(), "variance"].to_numpy()
        mask = df.metric == "CUPED " + metric
        df.loc[mask, "reduction"] = 1 - df.loc[mask, "variance"].to_numpy() / raw
    return df


def replay(reps: int = 100, seed: int = 907) -> pd.DataFrame:
    """Score estimates against the structural simulator only after estimation."""
    rows = []
    for i in range(reps):
        cfg = {**design("checkout"), "customers": 1800, "seed": seed + i}
        sim = simulate("checkout", cfg, materialize=False)
        d = sim.outcomes
        t = (d.arm != cfg["control"]).to_numpy()
        for metric in ["conversion", "revenue", "profit"]:
            y = d[metric].to_numpy()
            for adjusted in [False, True]:
                values = cuped(y, d.pre_spend)[0] if adjusted else y
                e = compare(values[~t], values[t], metric == "conversion" and not adjusted)
                truth = sim.oracle[metric + "_expected"].mean()
                rows.append(
                    dict(
                        run=i,
                        metric=metric,
                        cuped=adjusted,
                        estimate=e.effect,
                        expected=truth,
                        realized=sim.oracle[metric + "_realized"].mean(),
                        error=e.effect - truth,
                        covered=e.low <= truth <= e.high,
                        width=e.high - e.low,
                    )
                )
    return pd.DataFrame(rows)


def planned_check(reps: int = 5000, seed: int = 8311) -> dict:
    """Independent precision check at the planned sample size (marginal Bernoulli)."""
    rng = np.random.default_rng(seed)
    n = plan_size(0.03, baseline=0.15)["total"]
    records = []
    for _ in range(reps):
        m = rng.binomial(n, 0.5)
        est = compare(rng.random(n - m) < 0.15, rng.random(m) < 0.18, True)
        records.append((est.effect, est.low, est.high, est.p, srm([n - m, m], [0.5, 0.5])))
    return summarize(records, 0.03)
