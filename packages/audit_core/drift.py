import numpy as np
import pandas as pd
from scipy.stats import (
    ks_2samp,
    chi2_contingency,
    fisher_exact,
    false_discovery_control,
)
from .base import labels, UNCLEAR, SKIP
from .evaluation import pairs


def sparse_test(a, b, seed):
    # Integer numerator of TV avoids floating-point differences at ties.
    from scipy.stats import random_table

    pooled = (a + b).astype(int)
    n, m = int(a.sum()), int(b.sum())
    statistic = np.abs(a * m - b * n).sum()
    rng = np.random.default_rng(seed)
    hits = 0
    for offset in range(0, 19999, 500):
        tables = random_table.rvs(
            [n, m], pooled, size=min(500, 19999 - offset), random_state=rng
        )
        hits += int(
            (np.abs(tables[:, 0] * m - tables[:, 1] * n).sum(axis=1) >= statistic).sum()
        )
    return (1 + hits) / 20000


def drift(a):
    r, d, c = a.ref, a.d, a.c
    if r is None:
        return a.skip(
            "Drift",
            "D.reference",
            "Distribution comparison",
            "Add a reference dataset.",
        )
    if not (a.features or c.target or c.prediction or c.probability or c.probabilities):
        a.skip(
            "Drift",
            "D.features",
            "Distribution comparison",
            "Choose one or more shared features.",
        )
    tests = []
    plots = {}
    for k in dict.fromkeys(
        a.features
        + [
            v
            for v in [c.target, c.prediction, c.probability, *c.probabilities.values()]
            if v
        ]
    ):
        if k not in r:
            a.skip(
                "Drift",
                "D.value." + k,
                k + " · distribution",
                "Match reference schema.",
            )
            continue
        x, y = r[k].dropna(), d[k].dropna()
        u, v = r[k].isna(), d[k].isna()
        missing = [[u.sum(), len(x)], [v.sum(), len(y)]]
        tests.append(
            (
                "null",
                k,
                len(r),
                len(d),
                abs(u.mean() - v.mean()),
                fisher_exact(missing).pvalue
                if min(len(r), len(d)) >= 20 and 0 < u.sum() + v.sum() < len(r) + len(d)
                else None,
                "Fisher exact test, absolute missing-rate difference",
            )
        )
        if min(len(x), len(y)) < 20:
            a.skip(
                "Drift",
                "D.value." + k,
                k + " · distribution",
                "Need 20 observed values per sample.",
                True,
                len(y),
            )
            continue
        if all(pd.api.types.is_numeric_dtype(z) for z in [x, y]) and not (
            k in (c.target, c.prediction) and c.task == "classification"
        ):
            effect, p = ks_2samp(x, y, method="auto")
            method = "Two-sample KS distance (SciPy auto), continuous observations assumed. Ties affect p."
            bins = np.histogram_bin_edges(pd.concat([x, y]).astype(float), bins=30)
            A, B = [np.histogram(z, bins=bins)[0] for z in [x, y]]
            plots[k] = [
                dict(
                    value=float(bins[i] + bins[i + 1]) / 2,
                    reference=A[i] / len(x),
                    current=B[i] / len(y),
                )
                for i in range(30)
            ]
        else:
            A, B = (
                pd.concat([labels(z).value_counts() for z in [x, y]], axis=1)
                .fillna(0)
                .sort_index()
                .values.T
            )
            effect = abs(A / A.sum() - B / B.sum()).sum() / 2
            method = "Pearson chi-square, total variation distance"
            p = None
            if len(A) > 1:
                _, p, _, exp = chi2_contingency([A, B], correction=False)
                if exp.min() < 5:
                    if len(A) == 2:
                        p = fisher_exact([A, B]).pvalue
                        method = "Two-sided Fisher exact, total variation distance"
                    elif len(A) <= 128:
                        p = sparse_test(A, B, c.seed)
                        method = f"Conditional Monte Carlo TV distance, 19999 random tables with fixed margins, plus-one p, seed {c.seed}"
                    else:
                        p = None
                        method = "Sparse table exceeds 128-level simulation cap. Descriptive total variation only"
        tests.append(("value", k, len(x), len(y), effect, p, method))
    valid = [row[5] for row in tests if row[5] is not None]
    corrected = iter(false_discovery_control(valid, method="by") if valid else [])
    a.data["drift"] = plots
    for kind, k, n, m, e, p, method in tests:
        q = next(corrected) if p is not None else None
        state = (
            UNCLEAR
            if min(n, m) < 20
            else SKIP
            if p is None and e == 0
            else UNCLEAR
            if q is None
            else q < c.alpha and e >= c.effect
        )
        a.add(
            "Drift",
            "D." + kind + "." + k,
            k + (" · missingness" if kind == "null" else " · distribution"),
            state,
            dict(
                effect=e,
                p=p,
                q=q,
                reference_n=n,
                current_n=m,
                family_size=len(valid),
                reason=(
                    "Insufficient sample"
                    if min(n, m) < 20
                    else "No pooled variation"
                    if e == 0
                    else "Sparse level limit"
                )
                if p is None
                else None,
            ),
            f"BY q < {c.alpha} and effect ≥ {c.effect}",
            method
            + ". Independent samples. Benjamini–Yekutieli across eligible shift tests.",
            "Need 20 per cohort. Constant categorical margins are untested. Monte Carlo p has finite resolution. Shift alone does not establish degradation.",
            "Inspect collection changes and evaluate on new labels.",
            m,
        )
    old, new = pairs(r, c), pairs(d, c)
    if min(len(old), len(new)):
        cls = c.task == "classification"

        def metric(z):
            return (
                (z.actual == z.predicted).mean()
                if cls
                else (z.actual - z.predicted).abs().mean()
            )

        before, after = metric(old), metric(new)
        a.add(
            "Drift",
            "D.performance",
            "Performance change",
            UNCLEAR,
            {
                "metric": "accuracy" if cls else "MAE",
                "reference": before,
                "current": after,
                "delta": after - before,
                "reference_n": len(old),
            },
            "Descriptive only, no degradation threshold",
            "Current minus reference, complete pairs.",
            "Cohort mix and label changes can confound comparisons.",
            "Validate stable label definitions and investigate sampling uncertainty.",
            len(new),
        )
    else:
        a.skip(
            "Drift",
            "D.performance",
            "Performance change",
            "Supply predictions and targets in both datasets.",
        )
