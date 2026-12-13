"""Held-out validation. Only external reference comparisons need validation.lock."""

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st
from audit_core import Config, run


def test_fairlearn_and_statsmodels():
    fl = pytest.importorskip("fairlearn.metrics")
    sm = pytest.importorskip("statsmodels.stats.proportion")
    rng = np.random.default_rng(29761)
    g = np.repeat(["lake", "hill", "plain"], 360)
    y = rng.binomial(1, 0.35, len(g))
    p = rng.binomial(1, np.where(g == "hill", 0.71, 0.29))
    d = pd.DataFrame(dict(g=g, y=y, p=p))
    r = run(
        d,
        Config(
            modules=["Fairness"], group="g", prediction="p", target="y", positive="1"
        ),
    )
    f = r["findings"][0]
    assert f["status"] == "issue detected"
    ev = f["evidence"]
    assert ev["demographic_parity"] == pytest.approx(
        fl.demographic_parity_difference(y, p, sensitive_features=g)
    )
    assert ev["equalised_odds"] == pytest.approx(
        fl.equalized_odds_difference(y, p, sensitive_features=g)
    )
    for row in ev["groups"]:
        mask = g == row["group"]
        n = sum(mask)
        correct = sum(p[mask] == y[mask])
        assert row["ci95"] == pytest.approx(
            sm.proportion_confint(correct, n, method="wilson")
        )
        assert row["accuracy_simultaneous"] == pytest.approx(
            sm.proportion_confint(correct, n, alpha=0.05 / 12, method="beta")
        )


@pytest.mark.parametrize("task", ["regression", "classification"])
def test_shap_reference(task):
    shap = pytest.importorskip("shap")
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import StandardScaler

    rng = np.random.default_rng(84433)
    x = rng.normal(size=(456, 4))
    score = x @ np.array([0.6, -1, 0.1, 0.4]) + rng.normal(size=456)
    binary = task == "classification"
    y = np.where(score > 0, "admit", "hold") if binary else score
    df = pd.DataFrame(x, columns=list("abcd")).assign(y=y)
    c = Config(
        target="y",
        positive="admit",
        adapter=True,
        task=task,
        modules=["Explainability"],
        local_row=7,
    )
    out = run(df.iloc[320:], c, df.iloc[:320])["data"]
    scaler = StandardScaler().fit(x[:320])
    X = scaler.transform(x[:320])
    model = LogisticRegression() if binary else Ridge()
    model.fit(X, score[:320] > 0 if binary else score[:320])
    explainer = shap.LinearExplainer(
        model, shap.maskers.Independent(X, max_samples=len(X))
    )
    values = explainer.shap_values(scaler.transform(x[320:]))
    np.testing.assert_allclose(
        [v["local_shap"] for v in out["importance"]], values[7], atol=1e-12
    )
    np.testing.assert_allclose(
        [v["mean_abs_shap"] for v in out["importance"]],
        np.abs(values).mean(0),
        atol=1e-12,
    )


@given(
    st.lists(
        st.floats(0, 1, allow_nan=False, allow_infinity=False), min_size=20, max_size=80
    )
)
@settings(max_examples=15, deadline=None)
def test_metamorphic(scores):
    x = np.array(scores)
    d = pd.DataFrame(dict(score=x, y=np.arange(len(x)) % 2, p=(x > 0.6).astype(int)))
    for task in ["classification", "regression"]:
        config = Config(
            modules=["Evaluation"],
            task=task,
            target="y",
            prediction="p" if task == "classification" else "score",
            positive="1",
            probability="score" if task == "classification" else "",
        )
        a, b = [run(v, config)["data"]["metrics"] for v in (d, d.iloc[::-1])]
        for key in a:
            assert a[key] == pytest.approx(b[key])
    config = Config(modules=["Drift"])

    def shift(a, b):
        return next(
            f["evidence"]
            for f in run(a, config, reference=b)["findings"]
            if f["id"] == "D.value.score"
        )

    assert shift(d, d + 2) == shift(d + 2, d)


def test_independent_leakage_controls():
    rng = np.random.default_rng(700493)
    y = rng.integers(0, 2, 1200)
    d = pd.DataFrame({f"input{k}": y + rng.normal(0, 1.5, len(y)) for k in range(16)})
    d["outcome"] = np.where(y, "valid", "invalid")
    d["proxy"] = np.where(y, "q", "r")
    d["prior"] = 2 - y + rng.uniform(-0.2, 0.2, len(y))
    f = run(d, Config(target="outcome", modules=["Leakage"]))["findings"]
    assert {v["id"] for v in f if v["status"] == "issue detected"} == {
        "L.signal.proxy",
        "L.signal.prior",
    }
    assert all(
        v["status"] == "no issue detected"
        for v in f
        if v["id"].startswith("L.signal.input")
    )


def test_precision_of_large_null():
    n = 1600
    d = pd.DataFrame(dict(y=[1, 0] * n, g=["a"] * n + ["b"] * n, p=[1, 0] * n))
    r = run(
        d,
        Config(
            modules=["Fairness"], group="g", prediction="p", target="y", positive="1"
        ),
    )
    assert r["findings"][0]["status"] == "no issue detected"
    assert r["findings"][0]["evidence"]["bounds"]["selection"]["upper"] < 0.1


def test_subnormal_predictions():
    scores = [0.0] * 10 + [1.0e-310] * 10
    d = pd.DataFrame(dict(y=np.arange(20), p=scores))
    out = run(
        d, Config(modules=["Evaluation"], task="regression", target="y", prediction="p")
    )
    assert sum(row["n"] for row in out["data"]["segments"]) == 20


def test_reproducibility_and_missingness():
    import json
    from apps.api.worker import execute
    from apps.api.main import encode

    files = {"current": encode("csv", b"code,x\n1.0,2\n2.0,3\n")}
    body = {
        "files": files,
        "config": {
            "modules": ["Quality"],
            "rules": {"code": {"kind": "text", "allowed": ["1.0", "2.0"]}},
        },
    }
    reports = [execute(body) for _ in range(2)]
    for r in reports:
        del r["timestamp"], r["resources"]
        assert (
            next(v for v in r["findings"] if v["id"] == "Q.schema")["status"]
            == "no issue detected"
        )
    assert json.dumps(reports[0], allow_nan=False) == json.dumps(
        reports[1], allow_nan=False
    )


def test_sparse_row_order():
    d = pd.DataFrame(dict(category=list("ABCDE") * 100))
    r = pd.DataFrame(dict(category=["E"] * 439 + ["F"] + ["C"] * 60))
    c = Config(modules=["Drift"])
    assert (
        run(d, c, reference=r)["findings"]
        == run(d.iloc[::-1], c, reference=r.iloc[::-1])["findings"]
    )


def test_disparity_power():
    # Independent sensitivity check at a pre-specified large population disparity.
    from scipy.stats import binomtest

    cfg = Config(
        target="y", prediction="p", positive="1", group="g", modules=["Fairness"]
    )
    rng = np.random.default_rng(51401)
    d = pd.DataFrame(dict(y=[0, 1] * 500, g=["first"] * 500 + ["second"] * 500))
    flagged = 0
    for _ in range(100):
        d["p"] = rng.binomial(1, np.repeat([0.3, 0.7], 500))
        flagged += run(d, cfg)["findings"][0]["status"] == "issue detected"
    lower = binomtest(flagged, 100).proportion_ci().low
    print(
        f"Selection gap 0.4, n=500 per group: {flagged}/100 flagged, exact 95% lower {lower:.5f}"
    )
    assert lower > 0.85
