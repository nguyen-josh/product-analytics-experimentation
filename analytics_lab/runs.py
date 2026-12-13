"""Persist simulated observations, audit the ledger and report validation separately."""

import json
from itertools import product
from pathlib import Path

import duckdb
import pandas as pd

from .experiments import design, evaluate
from .inference import compare, cuped
from .reporting import save
from .simulation import Simulation, simulate
from .warehouse import DB, SQL


def audit(s: Simulation, cfg: dict, scenario: str) -> dict:
    with duckdb.connect() as con:
        con.register("assigns", s.assignments.assign(duration=cfg["window"]))
        con.register("ev", s.events)
        con.register("ledger", s.orders)
        fee = cfg["cost"] if scenario != "null" else 0.0
        con.register(
            "observed", s.outcomes.assign(intervention=fee * (s.outcomes.exposed != cfg["control"]))
        )
        return dict(con.execute((SQL / "sim_checks.sql").read_text()).fetchall())


def analyze(s: Simulation, cfg: dict, scenario: str) -> dict:
    """No counterfactual columns participate in estimation or trust decisions."""
    checks = audit(s, cfg, scenario)
    result = evaluate(s.outcomes, cfg)
    result["source"] = "Synthetic · " + scenario
    result["checks"] = checks
    if any(checks.values()):
        result["trust"]["issues"].extend(k for k, v in checks.items() if v)
        result.update(status="Investigate data quality", decisions=[], estimates=[])
    if result["trust"]["issues"]:
        return result
    d = s.outcomes
    adjusted, slope = cuped(d.revenue, d.pre_spend)
    t = (d.arm != cfg["control"]).to_numpy()
    raw = compare(d.revenue[~t], d.revenue[t])
    adj = compare(adjusted[~t], adjusted[t])
    result["cuped"] = dict(
        metric="revenue",
        slope=slope,
        raw=raw.row(),
        adjusted=adj.row(),
        reduction=1 - adjusted.var() / d.revenue.var(ddof=0) if d.revenue.var() > 0 else None,
    )
    result["exploratory"] = {}
    for mobile, g in d.groupby("mobile"):
        y = g[cfg["primary"]]
        treatment = g.arm != cfg["control"]
        if min(treatment.sum(), (~treatment).sum()) >= 2:
            result["exploratory"]["Mobile" if mobile else "Desktop"] = compare(
                y[~treatment], y[treatment], cfg["primary"] == "conversion"
            ).row()
    return result


def run(
    name: str, scenario: str = "clean", db: Path = DB, folder: Path = Path("reports"), **overrides
) -> dict:
    cfg = {**design(name), **overrides}
    s = simulate(name, cfg, scenario)
    result = analyze(s, cfg, scenario)
    db.parent.mkdir(parents=True, exist_ok=True)
    identifier = f"{name}_{scenario}"
    # Name and scenario have been validated by simulate.
    with duckdb.connect(str(db)) as con:
        con.execute("begin transaction; create schema if not exists sim")
        con.execute("""create table if not exists sim.experiments (
            experiment_id varchar primary key, scenario varchar, hypothesis varchar,
            population varchar, primary_metric varchar, window_days int, settings json)""")
        con.execute(
            "insert or replace into sim.experiments values (?, ?, ?, ?, ?, ?, ?)",
            [
                identifier,
                scenario,
                cfg["hypothesis"],
                cfg["population"],
                cfg["primary"],
                cfg["window"],
                json.dumps(cfg),
            ],
        )
        for table in ("assignments", "events", "orders", "outcomes"):
            con.register("observations", getattr(s, table))
            con.execute(f"create or replace table sim.{identifier}_{table} as from observations")
            con.unregister("observations")
        con.execute("commit")
    save(folder / (identifier + ".json"), result)
    # Store the oracle in a separate directory and never join it to the warehouse.
    oracle = db.parent / "oracle"
    oracle.mkdir(exist_ok=True)
    s.oracle.to_parquet(oracle / (identifier + ".parquet"), index=False)
    cols = [c for c in s.oracle if c.endswith(("_expected", "_realized"))]
    save(
        oracle / (identifier + ".json"),
        dict(
            ate=s.oracle[cols].mean().to_dict(),
            by_mobile=s.oracle.groupby("mobile")[cols].mean().to_dict("index"),
        ),
    )
    return result


def sensitivity() -> pd.DataFrame:
    """Common random numbers across price/margin, lift and return assumptions."""
    cfg = design("shipping")
    rows = []
    for lift, extra_returns in product([0.03, 0.06, 0.12], [0, 0.01, 0.05]):
        # Separate gross retained value from shipping expense for cheap repricing.
        c = {**cfg, "margin": 1.0, "shipping": 0.0, "lift": lift, "return_lift": extra_returns}
        d = simulate("shipping", c, materialize=False).outcomes
        t = d.arm != cfg["control"]
        for fee, margin in product([2.0, 5.0, 8.0], [0.25, 0.35, 0.50]):
            y = d.profit * margin - fee * d.orders * t
            e = compare(y[~t], y[t])
            rows.append(
                dict(
                    shipping=fee,
                    margin=margin,
                    lift=lift,
                    return_lift=extra_returns,
                    effect=e.effect,
                    low=e.low,
                    high=e.high,
                )
            )
    return pd.DataFrame(rows)
