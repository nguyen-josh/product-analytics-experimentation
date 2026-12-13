"""Rebuildable local tables. Every report carries source labels."""

import json
from pathlib import Path

import numpy as np

from .experiments import design, evaluate
from .inference import bootstrap
from .product import breakdown, friction, funnel, kpis, retention
from .warehouse import DB, load


def clean(value):
    """Serialize NumPy scalars and undefined/infinite estimates as strict JSON."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, np.generic):
        return clean(value.item())
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def save(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean(report), indent=2, allow_nan=False) + "\n")


def report(db: Path = DB, folder: Path = Path("reports")) -> None:
    labels, s, d = load(db)
    long = "published" in labels["ga4.raw"]
    r = evaluate(d, design("email"))
    if not r["trust"]["issues"]:
        r["bootstrap_95"] = {
            a: bootstrap(
                d.loc[d.arm == r["design"]["control"], "revenue"], d.loc[d.arm == a, "revenue"]
            ).tolist()
            for a in r["design"]["treatments"]
        }
    save(folder / "email.json", dict(source=labels["hillstrom.raw"], **r))
    save(
        folder / "store.json",
        dict(source=labels["ga4.raw"], kpis=kpis(s), funnel=funnel(s, long).to_dict("records")),
    )
    for key in ["device", "medium", "audience", "week"]:
        friction(s, long, key).to_csv(folder / f"funnel_{key}.csv", index=False)
        breakdown(s, key).to_csv(folder / f"kpis_{key}.csv", index=False)
    breakdown(s, "day").to_csv(folder / "daily.csv", index=False)
    rates, cohorts = retention(s)
    rates.to_csv(folder / "retention.csv")
    cohorts.to_csv(folder / "cohorts.csv")
