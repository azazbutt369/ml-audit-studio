import numpy as np
import pandas as pd
import pytest
from hypothesis import given, strategies as st, settings
from sklearn import metrics as m
from audit_core import run, Config


def evaluate(d, **kw):
    return run(d, Config(target="y", prediction="p", modules=["Evaluation"], **kw))


def test_binary_from_counts():
    d = pd.DataFrame(
        dict(
            y=[1, 1, 1, 0, 0, 0, 0, 1],
            p=[1, 1, 0, 1, 0, 0, 0, 1],
            prob=[0.98, 0.84, 0.2, 0.6, 0.1, 0.3, 0.25, 0.51],
        )
    )
    report = evaluate(d, probability="prob", positive="1")
    data = report["data"]
    scores = data["metrics"]
    assert data["matrix"] == [[3, 1], [1, 3]]
    for average in ["micro", "macro", "weighted", "binary"]:
        for metric in ["precision", "recall", "f1"]:
            assert scores[average + "_" + metric] == 0.75
    assert scores["accuracy"] == 0.75
    assert scores["log_loss"] == pytest.approx(m.log_loss(d.y, d.prob))
    assert scores["brier"] == pytest.approx(m.brier_score_loss(d.y, d.prob))
    assert scores["roc_auc"] == pytest.approx(
        np.mean([a > b for a in d.prob[d.y == 1] for b in d.prob[d.y == 0]])
    )
    prec, rec, _ = m.precision_recall_curve(d.y, d.prob)
    assert data["curves"][0]["pr_auc_trapezoidal"] == pytest.approx(
        -np.trapezoid(prec, rec)
    )
    assert sum(z["n"] for z in data["calibration"]) == 8
    assert data["thresholds"][10]["f1"] == 0.75
    assert [e["row"] for e in data["errors"]] == [2, 3]
    assert all(f["status"] != "issue detected" for f in report["findings"])


def test_multiclass_and_rare():
    d = pd.DataFrame(
        {
            "y": ["b"] * 80 + ["a"] * 19 + ["c"],
            "p": ["b"] * 100,
            "A": 0.15,
            "B": 0.8,
            "C": 0.05,
        }
    )
    out = evaluate(d, probabilities=dict(c="C", b="B", a="A"))["data"]
    assert out["metrics"]["log_loss"] == pytest.approx(
        m.log_loss(d.y, d[["A", "B", "C"]])
    )
    assert out["metrics"]["brier"] == pytest.approx(
        m.brier_score_loss(d.y, d[["A", "B", "C"]])
    )
    assert out["metrics"]["roc_auc"] == 0.5
    assert out["by_class"][-1]["support"] == 1
    for avg in ["micro", "macro", "weighted"]:
        assert out["metrics"][avg + "_f1"] == pytest.approx(
            m.f1_score(d.y, d.p, average=avg)
        )


@pytest.mark.parametrize("prob", [[1, -1], [1, None], [0.4, 1.1]])
def test_bad_probabilities(prob):
    d = pd.DataFrame(dict(y=[0, 1], p=[0, 1], prob=prob))
    r = evaluate(d, probability="prob", positive="1")
    assert "roc_auc" not in r["data"]["metrics"]
    assert r["findings"][0]["status"] == "inconclusive"


def test_regression_reference():
    d = pd.DataFrame(dict(y=[0, 1e-12, 3, -4, 8, None], p=[1, 2, 5, -6, 11, 0]))
    out = evaluate(d, task="regression")["data"]
    s = out["metrics"]
    z = d.dropna()
    e = z.y - z.p
    assert s["excluded_percentage_rows"] == 2
    assert s["mape_percent"] == pytest.approx(100 * (2 / 3 + 0.5 + 3 / 8) / 3)
    assert s["mae"] == pytest.approx(abs(e).mean())
    assert s["mse"] == pytest.approx((e**2).mean())
    assert s["rmse"] == pytest.approx(np.sqrt((e**2).mean()))
    assert s["r2"] == pytest.approx(1 - (e**2).sum() / ((z.y - z.y.mean()) ** 2).sum())
    assert out["errors"][0]["residual"] == -3
    assert (
        evaluate(pd.DataFrame(dict(y=[0, 0], p=[1, 2])), task="regression")["data"][
            "metrics"
        ]["r2"]
        is None
    )


@given(
    st.lists(st.tuples(st.integers(0, 2), st.integers(0, 2)), min_size=3, max_size=80)
)
@settings(max_examples=25, deadline=None)
def test_row_order_and_duplication(pairs):
    d = pd.DataFrame(pairs, columns=["y", "p"])
    before = evaluate(d)["data"]["metrics"]
    after = evaluate(pd.concat([d.iloc[::-1]] * 2))["data"]["metrics"]
    for k in before:
        if k != "accuracy_ci95":
            assert before[k] == pytest.approx(after[k])


def test_unsupported():
    r = run(pd.DataFrame(dict(x=[1, None])), Config())
    assert "metrics" not in r["data"]
    for item in r["findings"]:
        assert {
            "id",
            "evidence",
            "n",
            "reference",
            "method",
            "limitations",
            "next_step",
        } <= item.keys()
        if item["module"] in {
            "Fairness",
            "Evaluation",
            "Drift",
            "Explainability",
            "Robustness",
        }:
            assert item["status"] == "not tested"
