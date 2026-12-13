"""Fixed-horizon inference on one independent row per assigned customer."""

from dataclasses import asdict, dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class Estimate:
    n_control: int
    n_treatment: int
    control: float
    treatment: float
    effect: float
    relative: float | None
    low: float
    high: float
    p: float

    def row(self) -> dict:
        return asdict(self)


def sample(values) -> np.ndarray:
    x = np.asarray(values, dtype=float)
    if x.ndim != 1 or x.size < 2 or not np.isfinite(x).all():
        raise ValueError("Need at least two complete, finite observations per arm")
    return x


def wilson(p: float, n: int, z: float) -> tuple[float, float]:
    """Wilson score bounds, including the zero-event boundary."""
    c = p + z * z / (2 * n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / (1 + z * z / n), (c + h) / (1 + z * z / n)


def compare(control, treatment, binary: bool = False, alpha: float = 0.05) -> Estimate:
    """Newcombe CI and score/Fisher test for rates, Welch for unequal-variance means."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must lie in (0,1)")
    x, y = sample(control), sample(treatment)
    n, m = len(x), len(y)
    a, b = x.mean(), y.mean()
    d = b - a
    if binary:
        if not (np.isin(x, [0, 1]).all() and np.isin(y, [0, 1]).all()):
            raise ValueError("Rates require binary data")
        z = stats.norm.isf(alpha / 2)
        la, ua = wilson(a, n, z)
        lb, ub = wilson(b, m, z)
        low = d - np.hypot(b - lb, ua - a)
        high = d + np.hypot(ub - b, a - la)
        pool = (x.sum() + y.sum()) / (n + m)
        if min(n, m) * min(pool, 1 - pool) < 5:
            p = stats.fisher_exact([[x.sum(), n - x.sum()], [y.sum(), m - y.sum()]]).pvalue
        else:
            p = 2 * stats.norm.sf(abs(d) / np.sqrt(pool * (1 - pool) * (1 / n + 1 / m)))
    else:
        v, w = x.var(ddof=1) / n, y.var(ddof=1) / m
        if v + w == 0:
            # A sample of all zero spend cannot certify zero uncertainty.
            low, high, p = -np.inf, np.inf, 1.0
        else:
            df = (v + w) ** 2 / (v * v / (n - 1) + w * w / (m - 1))
            half = stats.t.isf(alpha / 2, df) * np.sqrt(v + w)
            low, high = d - half, d + half
            p = 2 * stats.t.sf(abs(d) / np.sqrt(v + w), df)
    return Estimate(n, m, a, b, d, d / a if a else None, low, high, p)


def holm(values) -> np.ndarray:
    p = np.asarray(values, dtype=float)
    if not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise ValueError("Invalid p-values")
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    adjusted[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return adjusted


def bootstrap(
    control, treatment, reps: int = 1000, seed: int = 101, alpha: float = 0.05
) -> np.ndarray:
    """Percentile sensitivity interval with resampling inside each arm."""
    x, y = sample(control), sample(treatment)
    rng = np.random.default_rng(seed)
    draws = [rng.choice(y, len(y)).mean() - rng.choice(x, len(x)).mean() for _ in range(reps)]
    return np.quantile(draws, [alpha / 2, 1 - alpha / 2])


def srm(counts, allocation) -> float:
    n = np.asarray(counts)
    p = np.asarray(allocation)
    if (
        n.shape != p.shape
        or (n < 0).any()
        or not n.sum()
        or not np.isclose(p.sum(), 1)
        or (p <= 0).any()
    ):
        raise ValueError("Invalid arm sizes or planned shares")
    return stats.chisquare(n, n.sum() * p / p.sum()).pvalue


def cuped(y, pre) -> tuple[np.ndarray, float]:
    """Center a pre-period covariate and estimate a pooled, arm-blind slope."""
    y, x = sample(y), sample(pre)
    if len(y) != len(x):
        raise ValueError("Mismatched covariate length")
    x = x - x.mean()
    slope = x @ (y - y.mean()) / (x @ x) if x @ x else 0.0
    return y - slope * x, slope
