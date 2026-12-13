"""Policy selection and randomized off-policy value tests."""

import numpy as np
import pandas as pd
import pytest

from analytics_lab.experiments import design
from analytics_lab.ingest import ARMS
from analytics_lab.targeting import contributions, partitions, predict, targeting
from analytics_lab.warehouse import build, load


def test_known_policy_scores():
    d = pd.DataFrame({"arm": ARMS, "revenue": [1.0, 10.0, 20.0]})
    cfg = {**design("email"), "allocation": [0.5, 0.25, 0.25]}
    rev, net = contributions(d, np.array([0, 1, 1]), cfg)
    np.testing.assert_allclose(rev, [2, 40, 0])
    np.testing.assert_allclose(net, [0.8, 15.98, -0.02])
    with pytest.raises(ValueError):
        contributions(d, np.array([0, 1, 2]), {**cfg, "allocation": [0, 0.5, 0.5]})


def test_heldout_values_never_train_the_policy(tmp_path):
    db = tmp_path / "test.duckdb"
    build(db)
    _, _, d = load(db)
    train, valid, test = partitions(d)
    assert len(set(train.uid) | set(valid.uid) | set(test.uid)) == len(d)
    p = targeting(d)
    assert len(p["policies"]) == 5
    for kind in ["Ridge", "Shallow tree"]:
        np.testing.assert_allclose(
            predict(train, test, kind), predict(train, test.assign(revenue=999), kind)
        )
    d.loc[test.index, "revenue"] *= 3
    alt = targeting(d)
    assert p["validation_profit"] == alt["validation_profit"]
    assert p["policies"][-1]["mix"] == alt["policies"][-1]["mix"]
    assert p["policies"][-1]["value"] != alt["policies"][-1]["value"]
