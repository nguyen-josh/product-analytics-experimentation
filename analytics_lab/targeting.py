"""Exploratory policy learning and honest three-arm randomized evaluation."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor

from .experiments import design, diagnostics
from .inference import compare
from .ingest import ARMS

NUMERIC = ["recency", "history", "mens", "womens", "newbie"]
CATEGORICAL = ["zip_code", "channel"]
FEATURES = NUMERIC + CATEGORICAL


def partitions(d: pd.DataFrame, seed: int = 81) -> tuple:
    """Stable, disjoint 50/20/30 allocation. Never split on outcomes."""
    fit, hold = train_test_split(d, test_size=0.50, random_state=seed, stratify=d.arm)
    tune, test = train_test_split(hold, test_size=0.60, random_state=seed + 1, stratify=hold.arm)
    return fit, tune, test


def predict(train: pd.DataFrame, target: pd.DataFrame, kind: str) -> np.ndarray:
    """T-learner. All encoding and fitting use training customers alone."""
    transform = ColumnTransformer(
        [
            ("scaled", StandardScaler(), NUMERIC),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
        ]
    )
    x = transform.fit_transform(train[FEATURES])
    z = transform.transform(target[FEATURES])
    estimates = []
    for arm in ARMS:
        model = (
            Ridge(alpha=1000)
            if kind == "Ridge"
            else DecisionTreeRegressor(
                max_depth=2, min_samples_leaf=max(10, len(train) // 30), random_state=44
            )
        )
        rows = (train.arm == arm).to_numpy()
        model.fit(x[rows], train.loc[rows, "revenue"])
        estimates.append(model.predict(z))
    return np.column_stack(estimates)


def choose(scores: np.ndarray, plan: dict) -> np.ndarray:
    """Select no message if neither treatment clears its own cost."""
    value = scores * plan["margin"] - np.array([0, plan["cost"], plan["cost"]])
    return value.argmax(axis=1)


def contributions(d: pd.DataFrame, actions: np.ndarray, plan: dict) -> tuple:
    """Horvitz-Thompson revenue and profit scores. Cost is known for every decision."""
    observed = pd.Categorical(d.arm, categories=ARMS).codes
    prob = np.asarray(plan["allocation"])
    if len(actions) != len(d) or (observed < 0).any() or not np.isin(actions, [0, 1, 2]).all():
        raise ValueError("Invalid policy inputs")
    if len(prob) != 3 or (prob <= 0).any() or not np.isclose(prob.sum(), 1):
        raise ValueError("All action probabilities must be known and positive")
    revenue = d.revenue.to_numpy() * (observed == actions) / prob[observed]
    return revenue, revenue * plan["margin"] - plan["cost"] * (actions != 0)


def interval(score: np.ndarray) -> dict:
    est = score.mean()
    half = 1.959963985 * score.std(ddof=1) / np.sqrt(len(score))
    return dict(effect=est, low=est - half, high=est + half)


def targeting(d: pd.DataFrame, seed: int = 81) -> dict:
    """Select a learner on validation profit. Evaluate all locked policies once."""
    cfg = design("email")
    if diagnostics(d, cfg)["issues"]:
        raise ValueError("Resolve assignment or outcome issues before policy analysis")
    train, valid, test = partitions(d.sort_values("uid"), seed)
    scores = {}
    for kind in ["Ridge", "Shallow tree"]:
        selected = choose(predict(train, valid, kind), cfg)
        scores[kind] = float(contributions(valid, selected, cfg)[1].mean())
    winner = max(scores, key=scores.get)
    # Freeze the winning training fit. No test outcomes enter the choices.
    pred = predict(train, test, winner)
    n = len(test)
    actions = {
        "No email": np.zeros(n, dtype=int),
        "All men's": np.ones(n, dtype=int),
        "All women's": np.full(n, 2, dtype=int),
        "Prior category": np.select([test.mens == 1, test.womens == 1], [1, 2], default=0),
        "Personalized": choose(pred, cfg),
    }
    scores_by_rule = {k: contributions(test, v, cfg) for k, v in actions.items()}
    base, baseprofit = scores_by_rule["No email"]
    policies = []
    for rule, (revenue, profit) in scores_by_rule.items():
        policies.append(
            dict(
                policy=rule,
                send_rate=(actions[rule] != 0).mean(),
                mix=(np.bincount(actions[rule], minlength=3) / n).tolist(),
                value=profit.mean(),
                incremental_revenue=(revenue - base).mean(),
                **interval(profit - baseprofit),
            )
        )
    contrasts = {
        rule: interval(scores_by_rule["Personalized"][1] - scores_by_rule[rule][1])
        for rule in ("All men's", "All women's", "Prior category")
    }
    # Incremental gain per eligible person as the ranked fraction grows.
    curves = []
    area = {}
    for j, rule in enumerate(["All men's", "All women's"], 1):
        order = np.argsort(-(pred[:, j] - pred[:, 0]), kind="stable")
        gains = np.r_[0, np.cumsum((scores_by_rule[rule][0] - base)[order]) / n]
        area[rule] = np.trapezoid(gains, dx=1 / n)
        for k in np.linspace(0, n, 21).round().astype(int):
            curves.append(
                dict(rule=rule, fraction=k / n, gain=gains[k], random_gain=k / n * gains[-1])
            )
    segments = []
    for flag in ["newbie", "mens", "womens"]:
        for value, g in train.groupby(flag):
            for arm in ARMS[1:]:
                ref = g.loc[g.arm == ARMS[0], "revenue"]
                alt = g.loc[g.arm == arm, "revenue"]
                segments.append(dict(group=f"{flag} = {value}", arm=arm, **compare(ref, alt).row()))
    return dict(
        seed=seed,
        sizes=[len(train), len(valid), n],
        margin=cfg["margin"],
        cost=cfg["cost"],
        model=winner,
        validation_profit=scores,
        policies=policies,
        contrasts=contrasts,
        curves=curves,
        auuc=area,
        training_segments=segments,
        recommendation="Confirm in a randomized policy test"
        if contrasts["All men's"]["low"] > 0 and contrasts["All women's"]["low"] > 0
        else "Keep a simple campaign and test personalization separately",
    )
