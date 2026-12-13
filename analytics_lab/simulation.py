"""Structural store simulator with paired potential outcomes and an isolated oracle."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.special import expit, logit

from .ingest import STEPS

SCENARIOS = (
    "clean",
    "null",
    "positive",
    "negative",
    "heterogeneous",
    "srm",
    "confounded",
    "logging",
    "missing",
    "duplicate",
    "conflict",
    "contamination",
)


@dataclass
class Simulation:
    assignments: pd.DataFrame
    events: pd.DataFrame
    orders: pd.DataFrame
    outcomes: pd.DataFrame
    oracle: pd.DataFrame


def weighted_day(rng, n, days):
    """Weekly variation in the distribution of entry dates."""
    weights = np.array([1, 1, 0.94, 1.03, 1.19, 1.36, 1.18])[np.arange(days) % 7]
    return rng.choice(days, n, p=weights / weights.sum())


def simulate(
    name: str, cfg: dict, scenario: str = "clean", *, materialize: bool = True
) -> Simulation:
    """Hold exogenous customer and shopping shocks fixed across both policies."""
    if scenario not in SCENARIOS or name not in ("checkout", "shipping"):
        raise ValueError("Unknown scenario or experiment")
    n = cfg["customers"]
    window = cfg["window"]
    if n < 4 or window < 1 or cfg["enrollment_days"] < 1 or not 0 < cfg["completion"] < 1:
        raise ValueError("Invalid customer count, duration or baseline")
    if not 0 < cfg["allocation"][1] < 1 or not np.isclose(sum(cfg["allocation"]), 1):
        raise ValueError("Invalid allocation")
    checkout = name == "checkout"
    rng = np.random.default_rng(cfg["seed"])
    uid = np.arange(n)
    ability, activity, taste = rng.normal(size=(3, n))
    tenure = rng.integers(1, 730, n) * (rng.random(n) > 0.24)
    sensitivity = expit(taste - 0.3 * ability)
    mobile = (rng.random(n) < 0.58).astype(int)
    habit = 0.30 * ability + 0.18 * activity
    baskets = cfg["aov"] * np.exp(habit - 0.5 * (0.30**2 + 0.18**2))
    propensity = 0.76 * ability + 0.42 * activity + 0.24 * (tenure > 0) - 0.32 * mobile
    frequency = np.exp(0.42 * activity + 0.23 * ability - 0.15)
    history = rng.poisson(frequency * 2 * expit(propensity) * np.minimum(tenure / 28, 1))
    pre = history * baskets * rng.lognormal(-0.08, 0.4, n)
    days = weighted_day(rng, n, cfg["enrollment_days"])
    start = (
        pd.Timestamp("2025-01-06")
        + pd.to_timedelta(days, unit="D")
        + pd.to_timedelta(rng.integers(420, 1260, n), unit="m")
    )
    prob = cfg["allocation"][1]
    if scenario == "srm":
        prob += 0.35 * (1 - prob)
    elif scenario == "confounded":
        prob = expit(logit(prob) + 1.8 * ability + mobile - 0.58)
    assigned = rng.random(n) < prob
    exposed = assigned.copy()
    if scenario == "contamination":
        exposed ^= rng.random(n) < 0.12
    names = np.array([cfg["control"], cfg["treatments"][0]])
    assignment = pd.DataFrame(
        dict(
            uid=uid,
            arm=names[assigned.astype(int)],
            assigned_at=start,
            exposed=names[exposed.astype(int)],
            tenure=tenure,
            mobile=mobile,
            pre_spend=pre,
        )
    )

    # One index session plus independent opportunities to return on later days.
    visitors = [uid]
    offsets = [np.zeros(n, dtype=int)]
    for day in range(1, window):
        p_return = np.clip(0.052 * frequency * (1 + 0.22 * ((days + day) % 7 >= 5)), 0, 0.65)
        visits = np.flatnonzero(rng.random(n) < p_return)
        visitors.append(visits)
        offsets.append(np.full(len(visits), day))
    who = np.concatenate(visitors)
    offset = np.concatenate(offsets)
    m = len(who)
    sid = np.arange(m)
    first = offset == 0
    ts = start[who] + pd.to_timedelta(offset, unit="D")
    device = np.where(first | (rng.random(m) < 0.86), mobile[who], 1 - mobile[who])
    view = rng.random(m) < expit(1.25 + 0.5 * activity[who])
    cart = view & (rng.random(m) < expit(-0.91 + 0.49 * propensity[who] - 0.19 * device))
    reach = cart & (rng.random(m) < expit(0.74 + 0.42 * propensity[who] - 0.23 * device))
    if checkout:
        view[first] = cart[first] = reach[first] = True
    baseline = expit(logit(cfg["completion"]) + propensity[who] - 0.16 * (device - mobile[who]))
    response = 0.58 + 0.72 * mobile if checkout else 0.45 + 1.1 * sensitivity
    delta = cfg["lift"] * response[who]
    if scenario == "negative":
        delta = -abs(delta)
    if scenario == "positive":
        delta = abs(delta)
    if scenario == "heterogeneous":
        delta = abs(delta) * np.where(mobile[who], 2.0, -1.0)
    active = scenario != "null"
    chance0 = baseline * reach
    chance1 = np.clip(baseline + delta * active, 0, 1) * reach
    shock = rng.random(m)
    returned = rng.random(m)
    base_amount = baskets[who] * rng.lognormal(-0.18, 0.6, m)
    cost = cfg["cost"] * active
    fee = cfg["shipping"] * active
    margin = cfg["margin"]

    def total(x):
        return np.bincount(who, weights=x, minlength=n)

    def world(t):
        chance = chance1 if t else chance0
        amount = np.round(base_amount * (1 + t * cfg["basket_change"] * active), 2)
        risk = np.clip(cfg["return_rate"] + t * cfg["return_lift"] * active, 0, 1)
        buy = shock < chance
        refund = buy & (returned < risk)
        revenue = amount * buy
        contribution = margin * revenue * (~refund) - t * fee * buy
        # The checkout primary uses only the qualifying session. Shipping uses any buy.
        convert = buy[:n] if checkout else total(buy) > 0
        p = chance[:n].copy()
        if not checkout:
            survival = np.ones(n)
            np.multiply.at(survival, who, 1 - chance)
            p = 1 - survival
        observed = dict(
            conversion=convert.astype(float),
            revenue=total(revenue),
            profit=total(contribution) - t * cost,
        )
        expected = dict(
            conversion=p,
            revenue=total(chance * amount),
            profit=total(chance * (margin * amount * (1 - risk) - t * fee)) - t * cost,
        )
        return observed, expected, buy, refund, revenue, contribution

    a, b = world(0), world(1)
    truth = {"uid": uid, "mobile": mobile}
    for k in a[0]:
        truth[k + "_0"] = a[0][k]
        truth[k + "_1"] = b[0][k]
        truth[k + "_realized"] = b[0][k] - a[0][k]
        truth[k + "_expected"] = b[1][k] - a[1][k]
    oracle = pd.DataFrame(truth)
    factual = {k: np.where(exposed, b[0][k], a[0][k]) for k in a[0]}
    bought, refund, amount, contribution = [np.where(exposed[who], b[i], a[i]) for i in range(2, 6)]
    outcomes = assignment.assign(**factual, orders=total(bought), returns=total(refund))
    logged = bought.copy()
    if scenario == "logging":
        logged &= ~(assigned[who] & (rng.random(m) < 0.32))
        outcomes["revenue"] = total(amount * logged)
        outcomes["conversion"] = (
            logged[:n].astype(float) if checkout else (total(logged) > 0).astype(float)
        )
    outcomes["logged_orders"] = total(logged)
    if scenario == "missing":
        outcomes.loc[rng.random(n) < 0.05, "revenue"] = np.nan
    if scenario in ("duplicate", "conflict"):
        extra = outcomes.iloc[: max(n // 100, 1)].copy()
        if scenario == "conflict":
            extra["arm"] = names[(~assigned[: len(extra)]).astype(int)]
        outcomes = pd.concat([outcomes, extra], ignore_index=True)
        assignment = outcomes[assignment.columns].copy()
    events = orders = pd.DataFrame()
    if materialize:
        # Prefix context at the qualifying checkout occurs before treatment.
        origin = ts - pd.to_timedelta(3 * (checkout & first).astype(int), unit="m")
        frames = []
        for i, mask in enumerate(
            [np.ones(m, dtype=bool), view, cart, reach, logged, refund & logged]
        ):
            frames.append(
                pd.DataFrame(
                    dict(
                        sid=sid[mask],
                        uid=who[mask],
                        mobile=device[mask],
                        event=(STEPS + ["return"])[i],
                        ts=origin[mask] + pd.Timedelta(minutes=i),
                    )
                )
            )
        events = pd.concat(frames, ignore_index=True)
        # Returns are linked to the originating order. Their delay is truncated
        # to available follow-up, so this is an in-window return probability.
        time_left = (window - offset[refund & logged]) * 1440 - 10
        delays = rng.integers(60, time_left)
        events.loc[events.event == "return", "ts"] += pd.to_timedelta(delays, unit="m")
        if scenario == "missing":
            events = events[~((events.event == "add_to_cart") & (rng.random(len(events)) < 0.25))]
        if scenario == "duplicate":
            events = pd.concat([events, events.iloc[:5]], ignore_index=True)
        orders = pd.DataFrame(
            dict(
                sid=sid[bought],
                uid=who[bought],
                ts=origin[bought] + pd.Timedelta(minutes=4),
                revenue=amount[bought],
                returned=refund[bought],
                shipping=fee * exposed[who[bought]],
                contribution=contribution[bought],
            )
        )
        timed = events.loc[
            events.event.isin(
                ["begin_checkout", "purchase", "return"] if checkout else STEPS + ["return"]
            )
        ]
        bounds = timed.groupby("uid").ts.agg(first_time="min", last_time="max")
        outcomes = outcomes.join(bounds, on="uid")
    return Simulation(assignment, events, orders, outcomes, oracle)
