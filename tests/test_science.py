"""Cases specified by the independent review and independent null simulations."""

import numpy as np
import pandas as pd
import pytest
from scipy.stats import false_discovery_control, ks_2samp, binomtest
from audit_core import run, Config
from apps.api.ingest import parse


def result(d, module, ref=None, train=None, **kw):
    return {
        f["id"]: f
        for f in run(d, Config(modules=[module], **kw), reference=ref, train=train)[
            "findings"
        ]
    }


def test_signal():
    rng = np.random.default_rng(3911)
    for classes in [2, 3]:
        y = np.arange(600) % classes
        for x in [
            y + rng.normal(0, 0.001, len(y)),
            np.char.add("c", (np.arange(len(y)) % (classes * 10)).astype(str)),
            y,
        ]:
            f = result(pd.DataFrame(dict(x=x, y=y.astype(str))), "Leakage", target="y")
            assert f["L.signal.x"]["status"] == "issue detected"
    y = np.arange(600) % 2
    f = result(
        pd.DataFrame(
            dict(x=y + rng.random(600), y=y, legitimate=y + rng.normal(0, 1, 600))
        ),
        "Leakage",
        target="y",
    )
    assert f["L.signal.x"]["status"] == "issue detected"
    assert f["L.signal.legitimate"]["status"] == "no issue detected"
    y = rng.normal(size=300)
    f = result(
        pd.DataFrame(dict(x=np.exp(4 * y), y=y)),
        "Leakage",
        task="regression",
        target="y",
    )
    assert f["L.signal.x"]["evidence"]["spearman"] == pytest.approx(1)


def fair(d, task="classification"):
    return result(
        d, "Fairness", target="y", prediction="p", group="g", positive="1", task=task
    )["F.group"]


def test_null_calibration():
    d = pd.DataFrame(dict(g=np.repeat([0, 1], 60), y=[0, 1] * 60))
    n = 300
    flags = 0
    for seed in range(n):
        d["p"] = np.random.default_rng(seed + 413).binomial(1, 0.5, len(d))
        flags += fair(d)["status"] == "issue detected"
    upper = binomtest(flags, n).proportion_ci().high
    print(f"Fair null: {flags}/{n}, exact 95% upper {upper:.5f}")
    assert upper < 0.05


def test_power_and_small_groups():
    d = pd.DataFrame(
        dict(
            y=[0, 1] * 1005,
            g=["a"] * 1000 + ["b"] * 1000 + ["c"] * 10,
            p=[1] * 900 + [0] * 1000 + [1] * 100 + [0, 1] * 5,
        )
    )
    f = fair(d)
    assert f["status"] == "issue detected"
    assert f["evidence"]["demographic_parity"] == pytest.approx(0.8)
    assert f["evidence"]["groups"][-1]["insufficient"]
    assert fair(d.assign(p=d.y))["status"] == "inconclusive"
    paired = d.iloc[:2000].assign(p=d.y)
    assert fair(paired)["evidence"]["bounds"]["selection"]["upper"] < 0.1
    assert fair(paired.groupby("g").head(120))["status"] == "inconclusive"
    large = pd.concat([d.iloc[:2000]] * 10, ignore_index=True)
    assert fair(large.assign(p=large.y))["status"] == "no issue detected"


def test_skew():
    d = pd.DataFrame(dict(y=np.zeros(60), p=[1000] + [0] * 59, g=[1] * 30 + [2] * 30))
    ev = fair(d, "regression")["evidence"]
    assert ev == fair(d.iloc[::-1].sort_values("g"), "regression")["evidence"]
    lo, hi = ev["groups"][0]["ci95"]
    assert 0 <= lo < 1000 / 30 < hi


def test_family_and_ks():
    rng = np.random.default_rng(953)
    a = pd.DataFrame(rng.normal(size=(25, 20)), columns=list("abcdefghijklmnopqrst"))
    b = a.copy()
    b["a"] = rng.normal(1, 1, 25)
    f = result(b, "Drift", ref=a)
    obs = [f["D.value." + k]["evidence"] for k in a]
    p = [ks_2samp(a[k], b[k], method="exact").pvalue for k in a]
    assert [v["q"] for v in obs] == pytest.approx(
        false_discovery_control(p, method="by")
    )
    assert obs[0]["p"] == pytest.approx(p[0])
    assert obs[0]["family_size"] == 20 and f["D.null.a"]["evidence"]["q"] is None
    a.loc[0, "b"] = b.loc[0, "b"] = np.nan
    e = result(a, "Drift", ref=b)["D.null.b"]["evidence"]
    assert e["p"] == 1 and e["family_size"] == 21
    assert result(a[:12], "Drift", ref=b)["D.null.b"]["evidence"]["q"] is None


def test_target_and_sparse():
    a = pd.DataFrame(dict(y=[0] * 1500, x=["A", "B"] * 750))
    f = result(a.assign(y=1, x=["A"] * 1499 + ["C"]), "Drift", ref=a, target="y")
    for k, e in [("x", 0.5), ("y", 1.0)]:
        v = f["D.value." + k]
        assert v["status"] == "issue detected" and v["evidence"][
            "effect"
        ] == pytest.approx(e)


def test_schema_and_infinity():
    d = parse(b"code\n1\n2\n3", "csv")
    assert (
        result(
            d, "Quality", rules={"code": {"kind": "text", "allowed": ["1", "2", "3"]}}
        )["Q.schema"]["status"]
        == "no issue detected"
    )
    d = pd.DataFrame(dict(x=[*range(50), np.inf, -np.inf]))
    for mod in ("Quality", "Drift"):
        f = result(d, mod, ref=d)
        assert f["Q.nonfinite"]["evidence"]["current"]["x"] == 2
    assert f["D.value.x"]["n"] == 50


def test_boundary():
    x = np.linspace(-1, 1, 100)
    t = pd.DataFrame(dict(x=x, y=(x > 0).astype(int)))
    f = result(
        pd.DataFrame(dict(x=[0.1] * 40, y=1)),
        "Robustness",
        train=t,
        adapter=True,
        target="y",
        stress=0.25,
        positive="1",
    )
    stress = {v["scenario"]: v for v in f["R.stress"]["evidence"]["results"]}
    assert (
        stress["Shift - x"]["degradation"] == 1
        and stress["Shift + x"]["degradation"] == 0
    )
