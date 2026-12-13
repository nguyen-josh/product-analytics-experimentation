"""Design calibration, faulty assignments, structural checks and oracle isolation."""

import numpy as np
import pytest

from analytics_lab.experiments import decide, design, evaluate
from analytics_lab.power import plan_size, power
from analytics_lab.runs import analyze, audit
from analytics_lab.simulation import simulate
from analytics_lab.validation import replay, trial_grid


def test_design():
    assert plan_size(0.02, baseline=0.49, traffic=1200)["total"] == 19620
    assert plan_size(0.5, sd=1)["total"] == 126
    assert plan_size(0.5, sd=1, share=0.2)["total"] > 126
    assert power(3000, 0, baseline=0.3) == pytest.approx(0.05)
    assert power(5000, 0.05, baseline=0.32) > 0.90
    with pytest.raises(ValueError):
        plan_size(0.2, baseline=0.9)


@pytest.mark.parametrize("name", ["checkout", "shipping"])
def test_paired_truth_and_ledger(name):
    cfg = {**design(name), "customers": 4000}
    s = simulate(name, cfg)
    a = s.outcomes
    assert not any(audit(s, cfg, "clean").values())
    assert len(s.events) > len(a)
    assert "revenue_0" not in a and not any(c.endswith("_expected") for c in a)
    for col in ["conversion", "revenue", "profit"]:
        np.testing.assert_allclose(
            a[col], np.where(a.arm == "Control", s.oracle[col + "_0"], s.oracle[col + "_1"])
        )
    result = analyze(s, cfg, "clean")
    assert not result["trust"]["issues"]
    s.oracle["revenue_1"] = 100000000.0
    assert analyze(s, cfg, "clean") == result
    null = simulate(name, cfg, "null")
    assert null.oracle.filter(regex="expected|realized").eq(0).all().all()
    assert simulate(name, cfg).outcomes.equals(s.outcomes)


@pytest.mark.parametrize(
    "scenario",
    ["srm", "confounded", "logging", "missing", "duplicate", "conflict", "contamination"],
)
def test_reject_broken_data(scenario):
    cfg = {**design("checkout"), "customers": 1400}
    s = simulate("checkout", cfg, scenario)
    result = analyze(s, cfg, scenario)
    assert result["trust"]["issues"]
    assert not result["decisions"]


def test_window_and_heterogeneity():
    cfg = {**design("checkout"), "customers": 3000}
    s = simulate("checkout", cfg, "heterogeneous")
    by = s.oracle.groupby("mobile").conversion_expected.mean()
    assert by[0] < 0 < by[1]
    s.outcomes.loc[0, "first_time"] = s.outcomes.assigned_at.min() - np.timedelta64(1, "D")
    assert not evaluate(s.outcomes, cfg)["decisions"]


def test_decision_rules():
    cfg = design("checkout")
    positive = dict(low=0.01, high=0.1, effect=0.04, adjusted_p=0.003)
    profit = dict(low=0.6, high=1)
    assert decide(positive, profit, "pass", cfg) == "Launch in stages"
    assert decide(positive, profit, "harm", cfg) == "Do not launch"
    assert decide(positive, dict(high=-1), "pass", cfg) == "Do not launch"
    assert decide({**positive, "effect": 0.012}, profit, "pass", cfg) == "Iterate and retest"
    assert decide({**positive, "low": -0.01}, profit, "pass", cfg) == "Run a new confirmatory test"


def test_validation_smoke_and_recovery():
    grid = trial_grid(24)
    rates = grid[grid.metric == "Conversion"].set_index("scenario")
    assert rates.at["SRM", "srm_detection"] > 0.9
    assert rates.at["large", "rejection"] > rates.at["small", "rejection"]
    assert abs(rates.at["A/A", "bias"]) < 0.015
    assert rates.at["confounded", "bias"] > 0.06
    assert rates.at["lost purchases", "bias"] < -0.015
    trials = replay(24).query("metric=='conversion' and not cuped")
    assert abs(trials.error.mean()) < 0.02
    assert trials.covered.mean() > 0.70


def test_scenario_isolation_and_separate_oracle(tmp_path):
    import duckdb

    from analytics_lab.runs import run

    db = tmp_path / "store.duckdb"
    for scenario in ["clean", "conflict", "clean"]:
        report = run("checkout", scenario, db, tmp_path, customers=1600)
        assert bool(report["decisions"]) == (scenario == "clean")
    with duckdb.connect(str(db)) as con:
        assert con.sql("select count(*) from sim.experiments").fetchall() == [(2,)]
        assert (
            con.sql("""select count(*) from information_schema.columns
            where table_schema='sim' and (column_name like '%_expected' or column_name like '%_realized')""").fetchall()
            == [(0,)]
        )
    assert (tmp_path / "oracle" / "checkout_clean.parquet").is_file()
