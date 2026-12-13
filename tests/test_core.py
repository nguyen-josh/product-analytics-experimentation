"""Offline source, product and statistical regression tests."""

import csv

import duckdb
import numpy as np
import pandas as pd
import pytest
from scipy import stats

from analytics_lab.experiments import design, evaluate
from analytics_lab.inference import bootstrap, compare, cuped, holm, srm
from analytics_lab.ingest import GA_COLUMNS, email_fixture
from analytics_lab.product import funnel, kpis, retention
from analytics_lab.warehouse import build, load


def test_options_and_boundaries():
    a = compare([0] * 10, [0] * 12, True)
    assert a.relative is None and a.low < 0 < a.high and a.p == 1
    x = [0] * 50 + [1250]
    y = [0, 0, 50, 2, 18]
    result = compare(x, y)
    reference = stats.ttest_ind(y, x, equal_var=False)
    assert result.p == pytest.approx(reference.pvalue)
    assert result.low == pytest.approx(reference.confidence_interval().low)
    assert np.array_equal(bootstrap(x, y, 100), bootstrap(x, y, 100))
    np.testing.assert_allclose(holm([0.04, 0.01, 0.03]), [0.06, 0.03, 0.06])
    assert srm([50, 50], [0.5, 0.5]) == 1
    assert srm([10, 90], [0.5, 0.5]) < 0.001
    assert cuped([1, 2, 3], [1, 1, 1])[1] == 0
    for bad in [[], [0], [np.nan, 0]]:
        with pytest.raises(ValueError):
            compare(x, bad)
    with pytest.raises(ValueError):
        compare(x, y, True)


def test_order_ties_duplicate_orders_and_repeat(tmp_path):
    db = tmp_path / "build.duckdb"
    file = tmp_path / "export.csv"
    with file.open("w", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(GA_COLUMNS)
        for sid, events in enumerate(
            [
                ["add_to_cart", "view_item", "begin_checkout", "purchase"],
                ["view_item", "add_to_cart", "begin_checkout", "purchase", "purchase"],
                ["view_item", "add_to_cart", "begin_checkout"],
            ]
        ):
            for j, event in enumerate(events):
                ts = 1604188800 + sid * 300 + (j if sid != 2 else 1)
                out.writerow(
                    [
                        "20201101",
                        ts * 10**6,
                        event,
                        "u",
                        sid,
                        "mobile",
                        "cpc",
                        str(sid) if event == "purchase" else "",
                        10 if event == "purchase" else "",
                        "[]",
                    ]
                )
    build(db, ga4=file)
    _, s, d = load(db)
    assert funnel(s).sessions.tolist() == [3, 3, 1, 1, 1]
    assert kpis(s)["orders"] == 2 and kpis(s)["repeat_rate"] == 1
    build(db, ga4=file)
    with duckdb.connect(str(db)) as con:
        assert con.sql("select sum(revenue) from ga4.orders").fetchall() == [(20,)]
    r = evaluate(d, design("email"))
    assert len(r["estimates"]) == 9 and len(r["decisions"]) == 2
    d.loc[0, "revenue"] = np.nan
    assert not evaluate(d, design("email"))["decisions"]


def test_censoring_distinguishes_zero_from_unknown():
    d = pd.DataFrame(
        {
            "day": pd.to_datetime(["2020-11-02", "2020-11-10", "2020-11-17"]),
            "uid": [1, 2, 2],
            "orders": [1, 0, 1],
            "revenue": [5, 0, 8],
        }
    )
    rates, _ = retention(d)
    assert rates.iloc[0, 1] == 0 and np.isnan(rates.iloc[1, 1])


def test_invalid_input_rolls_back(tmp_path):
    db = tmp_path / "demo.duckdb"
    build(db)
    old = load(db)[1]
    email_fixture(tmp_path / "bad.csv", 100)
    with pytest.raises(ValueError, match="incomplete release"):
        build(db, hillstrom=tmp_path / "bad.csv")
    assert len(load(db)[1]) == len(old)


def test_download_preserves_previous_file_on_corruption(tmp_path):
    from analytics_lab.ingest import digest, download

    target = tmp_path / "cache.csv"
    target.write_text("previous")
    file = tmp_path / "source.csv"
    file.write_text("verified")
    with pytest.raises(ValueError, match="checksum"):
        download(file.as_uri(), "incorrect", target)
    assert target.read_text() == "previous"
    download(file.as_uri(), digest(file), target)
    assert target.read_text() == "verified"


def test_real_labels_never_used_in_default_mode(tmp_path):
    import json

    from analytics_lab.reporting import report

    db = tmp_path / "demo.duckdb"
    build(db)
    report(db, tmp_path)
    for name in ["store", "email"]:
        output = json.loads((tmp_path / f"{name}.json").read_text())
        assert output["source"].startswith("Fixture")
    with duckdb.connect(str(db)) as con:
        assert (
            con.sql("select sum(units) from ga4.products").fetchall()
            == con.sql("select count(*) from ga4.orders").fetchall()
        )
