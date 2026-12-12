"""Regenerate intentional fixtures from the repository root."""

from pathlib import Path
import numpy as np
import pandas as pd
import json

root = Path(__file__).parent
rng = np.random.default_rng(71822)
catalog = {}


def save(key, name, d, c, expected, train=None, reference=None):
    files = {}
    for role, frame in [("current", d), ("train", train), ("reference", reference)]:
        if frame is None:
            continue
        files[role] = key + "_" + role + ".csv"
        frame.to_csv(root / files[role], index=False, float_format="%.8g")
    catalog[key] = dict(name=name, files=files, config=c, expected=expected)


def cohort(n, shift=0):
    income = np.round(rng.normal(62000 + shift, 13000, n), -1)
    age = rng.integers(19, 75, n)
    usage = rng.normal(45, 12, n).round(2)
    score = 1 / (1 + np.exp(-((income - 63000) / 13000 + (usage - 45) / 12 - 0.25)))
    return pd.DataFrame(
        dict(
            annual_income=income,
            age=age,
            utilization=usage,
            outcome=rng.binomial(1, score),
            prediction=(score >= 0.5).astype(int),
            probability=score,
        )
    )


cfg = dict(
    target="outcome",
    prediction="prediction",
    probability="probability",
    positive="1",
    features=["annual_income", "age", "utilization"],
    strategy="random",
    preprocessing="training only",
    adapter=True,
)
d = cohort(2400, 12500)
d.loc[:405, "utilization"] = np.nan
d.loc[:2, "age"] = [-2, 150, 200]
d.iloc[-15:] = d.iloc[300:315].values
save(
    "credit",
    "Credit risk",
    d,
    dict(cfg, rules={"age": {"kind": "numeric", "minimum": 18, "maximum": 100}}),
    [
        "D.value.annual_income",
        "D.null.utilization",
        "Q.missing",
        "Q.duplicate",
        "Q.schema",
    ],
    cohort(1200),
    cohort(2000),
)
clean = cohort(600)
clean = clean[
    clean.annual_income.between(34000, 90000) & clean.utilization.between(21, 69)
].reset_index(drop=True)
save("binary", "Binary classification", clean, cfg, [], cohort(750))
classes = rng.choice(["standard", "priority", "rare"], 500, p=[0.85, 0.13, 0.02])
multi = pd.DataFrame(
    dict(
        volume=rng.normal(size=500),
        label=classes,
        predicted=np.where(rng.random(500) < 0.25, "standard", classes),
    )
)
save(
    "multi",
    "Support triage",
    multi,
    dict(target="label", prediction="predicted"),
    ["Q.balance"],
)
x = rng.uniform(0, 40, 520)
reg = pd.DataFrame(
    dict(distance=x, cost=3 * x + rng.normal(size=520) * x / 2, estimate=3 * x)
)
reg.loc[:2, "cost"] = [0, -100, 2400]
save(
    "regression",
    "Delivery cost",
    reg,
    dict(
        task="regression",
        target="cost",
        prediction="estimate",
        rules={"cost": {"kind": "numeric", "minimum": 0}},
    ),
    ["Q.schema", "Q.outliers", "E.spread"],
    pd.DataFrame(
        dict(distance=x, cost=3 * x + rng.normal(size=520) * x / 2, estimate=3 * x)
    ).assign(distance=lambda f: f.distance + 0.01),
)
bad = clean.copy()
bad.loc[:95, "age"] = np.nan
save(
    "missing",
    "Incomplete records",
    pd.concat([bad, bad.iloc[:50]]),
    dict(cfg, adapter=False),
    ["Q.duplicate", "Q.missing"],
)
leak = clean.assign(post_decision=clean.outcome)
save(
    "leak",
    "Post-decision feature",
    leak,
    dict(cfg, features=cfg["features"] + ["post_decision"], adapter=False),
    ["L.signal.post_decision", "L.rows"],
    leak.iloc[:80],
)
groups = clean.assign(segment=np.where(np.arange(len(clean)) % 2, "A", "B"))
groups.prediction = np.where(groups.segment == "A", groups.outcome, 0)
save(
    "groups",
    "Service eligibility",
    groups.drop(columns="probability"),
    dict(target="outcome", prediction="prediction", positive="1", group="segment"),
    ["F.group"],
)
(root / "catalog.json").write_text(json.dumps(catalog, indent=2))
