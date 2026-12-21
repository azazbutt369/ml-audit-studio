import io
import numpy as np
import pandas as pd
from pypdf import PdfReader
import pytest
from apps.api.report import pdf
from audit_core import Config, run


def test_scale():
    d = pd.DataFrame(dict(x=np.random.default_rng(874).random(200)))

    def count(d):
        return next(
            f
            for f in run(d, Config(modules=["Quality"]))["findings"]
            if f["id"] == "Q.near"
        )["evidence"]["extra_rows"]

    assert count(d) == count(d * 1e6) < 3


def test_group_labels_and_variability():
    d = pd.DataFrame(
        dict(
            x=np.arange(80),
            y=np.arange(80),
            p=np.arange(80) + 1,
            g=[1.0] * 40 + [2.0] * 39 + [np.nan],
        )
    )
    c = Config(target="y", prediction="p", adapter=True, group="g", task="regression")
    data = run(d, c, d)["data"]
    assert [r["group"] for r in data["groups"]] == ["1", "2"]
    assert data["stress"] == run(d, c, d)["data"]["stress"]
    assert data["importance"][0]["permutation_sd"] > 0
    assert data["stress"][1]["repeats"] == 5 and data["stress"][1]["loss_sd"] > 0


def test_pdf_unicode():
    r = run(pd.DataFrame(dict(x=[1, 1])), Config(modules=["Quality"]))
    r.update(workspace="Δοκιμή · Пример", demo="", id="x")
    r["findings"][1]["next_step"] = "Échelle ≥ π"
    reader = PdfReader(io.BytesIO(pdf(r)))
    assert r["workspace"] in reader.metadata.title
    text = reader.pages[0].extract_text()
    assert "Échelle ≥ π" in text and r["workspace"] in text and "Passed" not in text


def test_calibration_and_spread():
    d = pd.DataFrame(dict(y=[0, 1, 0, 1], s=[0.1, 0.1, 0.7, 0.9]))
    r = run(
        d, Config(target="y", probability="s", positive="1", modules=["Evaluation"])
    )
    assert r["data"]["metrics"]["ece"] == pytest.approx((2 * 0.4 + 0.7 + 0.1) / 4)
    p = np.linspace(-5, 5, 401)
    y = p + np.random.default_rng(601).normal(0, 0.1 + p**2)
    y[0] = 1e-7
    r = run(
        pd.DataFrame(dict(y=y, p=p)),
        Config(target="y", prediction="p", task="regression", modules=["Evaluation"]),
    )
    assert r["findings"][0]["status"] == "issue detected"
    m = r["data"]["metrics"]
    assert m["wape_percent"] == pytest.approx(100 * abs(y - p).sum() / abs(y).sum())
    assert m["smape_percent"] == pytest.approx(
        200 * np.mean(abs(y - p) / (abs(y) + abs(p)))
    )
