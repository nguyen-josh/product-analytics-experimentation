"""Fixed-horizon two-sided normal approximations with unequal allocation."""

from math import ceil

import numpy as np
from scipy.stats import norm


def power(
    n: int,
    delta: float,
    *,
    baseline: float | None = None,
    sd: float | None = None,
    share: float = 0.5,
    alpha: float = 0.05,
) -> float:
    """Binary pooled score approximation or common-SD difference of means."""
    if not (0 < share < 1 and 0 < alpha < 1 and n >= 2 and np.isfinite(delta)):
        raise ValueError("Invalid design")
    m = max(1, min(n - 1, round(n * share)))
    c = n - m
    if baseline is not None:
        q = baseline + delta
        if not (0 < baseline < 1 and 0 < q < 1):
            raise ValueError("Baseline and alternative rates must be in (0,1)")
        pooled = (c * baseline + m * q) / n
        se0 = np.sqrt(pooled * (1 - pooled) * (1 / c + 1 / m))
        se1 = np.sqrt(baseline * (1 - baseline) / c + q * (1 - q) / m)
    elif sd and sd > 0:
        se0 = se1 = sd * np.sqrt(1 / c + 1 / m)
    else:
        raise ValueError("Provide a baseline rate or positive SD")
    cutoff = norm.isf(alpha / 2) * se0
    return float(norm.sf((cutoff - delta) / se1) + norm.cdf((-cutoff - delta) / se1))


def plan_size(delta: float, *, target: float = 0.8, traffic: int = 1000, **params) -> dict:
    """Invert the power curve, rounding to whole assignments."""
    if not 0 < target < 1 or not delta or traffic < 1:
        raise ValueError("Require nonzero change, positive traffic and power in (0,1)")
    share = params.get("share", 0.5)
    if not 0 < share < 1:
        raise ValueError("Invalid share")
    lo = ceil(2 / min(share, 1 - share)) - 1
    hi = lo + 1
    while power(hi, delta, **params) < target:
        hi *= 2
        if hi > 10**11:
            raise ValueError("Design impractically large")
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if power(mid, delta, **params) >= target:
            hi = mid
        else:
            lo = mid
    m = round(hi * share)
    return dict(
        total=hi,
        control=hi - m,
        treatment=m,
        days=ceil(hi / traffic),
        power=power(hi, delta, **params),
    )
