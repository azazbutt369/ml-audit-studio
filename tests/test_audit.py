import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from audit_core import run, Config


def issues(r):
    return {f["id"] for f in r["findings"] if f["status"] == "issue detected"}


def get(r, key):
    return next(f for f in r["findings"] if f["id"] == key)


def test_independent_quality():
    d = pd.DataFrame(
        dict(
            city=["LA", "la ", "la ", "LONDON", None],
            age=[22, 22.001, 22.001, -1, None],
            constant=[0] * 5,
        )
    )
    r = run(
        d,
        Config(
            modules=["Quality"],
            rules={
                "age": {"kind": "numeric", "minimum": 0},
                "city": {"kind": "text", "allowed": ["LA"]},
            },
        ),
    )
    assert {
        "Q.schema",
        "Q.duplicate",
        "Q.near",
        "Q.variants",
        "Q.dominant",
        "Q.missing",
    } <= issues(r)
    assert get(r, "Q.schema")["evidence"]["affected"] == {"age": 1, "city": 3}
    assert r["data"]["patterns"][0]["columns"] == ["city", "age"]


def test_methodology():
    d = pd.DataFrame(
        dict(
            f=np.arange(100) % 2,
            y=np.arange(100) % 2,
            patient=np.arange(100),
            date=pd.date_range("2021-01-01", periods=100).astype(str),
        )
    )
    r = run(
        d,
        Config(
            modules=["Leakage"],
            target="y",
            entity="patient",
            time="date",
            strategy="random",
            preprocessing="before split",
        ),
        train=d.iloc[:5],
    )
    assert {
        "L.rows",
        "L.groups",
        "L.time",
        "L.signal.f",
        "L.Preprocessing",
        "L.Validation",
    } <= issues(r)
    assert get(r, "L.time")["evidence"]["evaluation_matches"] == 5


def test_drift_held_out():
    rng = np.random.default_rng(875)
    ref = pd.DataFrame(
        dict(
            x=rng.uniform(size=1500),
            cat=["a", "b"] * 750,
            p=[1, 0] * 750,
            y=[1, 0] * 750,
        )
    )
    c = Config(target="y", prediction="p", modules=["Drift"])
    assert not issues(run(ref, c, reference=ref))
    now = ref.assign(x=ref.x + 2, cat="a", p=0)
    result = run(now, c, reference=ref)
    assert {"D.value.x", "D.value.cat", "D.value.p"} <= issues(result)
    assert get(result, "D.value.x")["evidence"]["effect"] == 1
    assert get(result, "D.value.cat")["evidence"]["effect"] == 0.5
    assert get(result, "D.performance")["evidence"]["delta"] == -0.5
    assert get(result, "D.performance")["status"] == "inconclusive"
    small = run(now.iloc[:10], c, reference=ref)
    assert get(small, "D.value.x")["status"] == "inconclusive"
    sparse = run(now.assign(cat=["rare"] + ["a"] * 1499), c, reference=ref)
    assert get(sparse, "D.value.cat")["status"] == "issue detected"


def test_fairness_denominators():
    d = pd.DataFrame(
        dict(
            y=[1, 0] * 120,
            p=[1, 0] * 60 + [0, 0] * 60,
            g=["east"] * 120 + ["west"] * 120,
        )
    )
    c = Config(
        modules=["Fairness"], target="y", prediction="p", group="g", positive="1"
    )
    g = get(run(d, c), "F.group")
    assert (
        g["evidence"]["demographic_parity"] == 0.5
        and g["evidence"]["equalised_odds"] == 1
    )
    assert g["evidence"]["groups"][0]["ci95"][0] > 0.95
    assert get(run(d.iloc[:130], c), "F.group")["status"] == "inconclusive"
    assert (
        get(run(d, c.model_copy(update={"group": ""})), "F.group")["status"]
        == "not tested"
    )


def test_linear_shap_and_stress():
    x = np.arange(200, dtype=float)
    d = pd.DataFrame(dict(a=x, y=4 * x + 2))
    c = Config(
        modules=["Explainability", "Robustness"],
        target="y",
        task="regression",
        adapter=True,
        local_row=2,
    )
    r = run(d.iloc[120:], c, train=d.iloc[:120])
    assert r["data"] == run(d.iloc[120:], c, train=d.iloc[:120])["data"]
    f = get(r, "X.linear")["evidence"]
    expected = 4 * 59.5 + 2 + 4 * (122 - 59.5) * 120 / 121
    assert f["base"] + f["features"][0]["local_shap"] == pytest.approx(expected)
    assert f["features"][0]["permutation_loss"] > 0
    assert r["data"]["stress"][0]["degradation"] > 0


def test_performance():
    d = pd.DataFrame(
        np.random.default_rng(801).normal(size=(10000, 12)),
        columns=list("ABCDEFGHIJKL"),
    )
    start = time.monotonic()
    run(d, Config(modules=["Quality", "Drift"]), reference=d.iloc[:2000])
    assert time.monotonic() - start < 15


root = Path("sample_data")
samples = json.loads((root / "catalog.json").read_text())


@pytest.mark.parametrize("key", samples)
def test_demo(key):
    sample = samples[key]
    r = run(
        **{role: pd.read_csv(root / file) for role, file in sample["files"].items()},
        config=Config(**sample["config"]),
    )
    assert set(sample["expected"]) <= issues(r)
    if key == "binary":
        assert not issues(r)
    json.dumps(r, allow_nan=False)
