import numpy as np
import pandas as pd
from sklearn import metrics as m
from scipy.stats import spearmanr, t
from .base import numeric, labels, interval, histogram, UNCLEAR


def pairs(d, c):
    if not c.target or not c.prediction or not {c.target, c.prediction} <= set(d):
        return pd.DataFrame()
    z = d[[c.target, c.prediction]].copy()
    z.columns = ["actual", "predicted"]
    if c.task == "regression":
        return z.apply(numeric).dropna().astype(float)
    return z.dropna().apply(labels)


def probability(a):
    c, d = a.c, a.d

    def unavailable(reason, uncertain=False):
        a.skip("Evaluation", "E.prob", "Probability metrics", reason, uncertain)

    if not c.target or not (c.probability or c.probabilities):
        return unavailable("Select a target and probability columns.")
    cols = list(c.probabilities.values()) or [c.probability]
    z = d[[c.target, *cols]].dropna()
    y = labels(z[c.target])
    P = z[cols].apply(numeric).to_numpy(float)
    if not len(y) or not np.isfinite(P).all() or (P < 0).any() or (P > 1).any():
        return unavailable("Supply complete probability vectors within [0,1].", True)
    if c.probability:
        if y.nunique() != 2 or c.positive not in set(y):
            return unavailable(
                "A single score needs both classes and a positive label.", True
            )
        classes = [next(iter(set(y) - {c.positive})), c.positive]
        P = np.column_stack([1 - P[:, 0], P[:, 0]])
    else:
        classes = list(c.probabilities)
        if (
            len(classes) < 2
            or set(y) != set(classes)
            or not np.allclose(P.sum(1), 1, rtol=0, atol=1e-6)
        ):
            return unavailable(
                "Match observed classes and ensure each vector sums to one.", True
            )
    Y = (y.to_numpy()[:, None] == np.array(classes)).astype(int)
    binary = len(classes) == 2 and c.positive in classes
    cal = []
    curves = []
    for i, label in enumerate(classes):
        if binary and label != c.positive:
            continue
        v, p = Y[:, i], P[:, i]
        precision, recall, _ = m.precision_recall_curve(v, p)
        curves.append(
            dict(
                label=label,
                roc_auc=m.roc_auc_score(v, p),
                pr_auc=m.auc(recall, precision),
                average_precision=m.average_precision_score(v, p),
            )
        )
        for b in range(10):
            mask = np.minimum((p * 10).astype(int), 9) == b
            if mask.any():
                cal.append(
                    dict(
                        label=label,
                        bin=b,
                        n=mask.sum(),
                        predicted=p[mask].mean(),
                        observed=v[mask].mean(),
                    )
                )
        if binary:
            a.data["thresholds"] = [
                dict(
                    threshold=s,
                    precision=m.precision_score(v, p >= s, zero_division=0),
                    recall=m.recall_score(v, p >= s),
                    f1=m.f1_score(v, p >= s),
                    selected=int((p >= s).sum()),
                )
                for s in sorted({j / 20 for j in range(21)} | {c.threshold})
            ]
    a.data.update(calibration=cal, curves=curves)
    metrics = dict(
        roc_auc=np.mean([r["roc_auc"] for r in curves]),
        pr_auc=np.mean([r["pr_auc"] for r in curves]),
        log_loss=-np.log(np.clip(P[Y == 1], np.finfo(float).eps, 1)).mean(),
        brier=np.square(Y - P).sum(1).mean() / (2 if len(classes) == 2 else 1),
    )
    a.data.setdefault("metrics", {}).update(metrics)
    a.add(
        "Evaluation",
        "E.prob",
        "Probability metrics",
        UNCLEAR if len(z) < 20 or y.value_counts().min() < 5 else False,
        {
            **metrics,
            "excluded": len(d) - len(z),
            "smallest_class_n": int(y.value_counts().min()),
        },
        "Valid probability vectors, at least 20 rows and 5 per observed class for descriptive review. No performance cutoff.",
        "Positive class or macro one-vs-rest AUC, trapezoidal PR area, ten equal-width reliability bins.",
        "Complete rows only. Sparse calibration bins and rare classes are unstable.",
        "Inspect bin counts and select a threshold on separate validation data.",
        len(z),
    )


def evaluate(a):
    c = a.c
    z = pairs(a.d, c)
    if c.task == "classification":
        probability(a)
    if z.empty:
        return a.skip(
            "Evaluation",
            "E.labels",
            "Prediction metrics",
            "Provide paired observed targets and predictions.",
            bool(c.prediction and c.target),
            0,
        )
    y, p = z.actual, z.predicted
    if c.task == "classification":
        classes = sorted(set(y) | set(p))
        if len(classes) > 30:
            return a.skip(
                "Evaluation",
                "E.labels",
                "Prediction metrics",
                "Use at most 30 classes or select regression.",
                True,
                len(z),
            )
        acc = m.accuracy_score(y, p)
        scores = dict(accuracy=acc, accuracy_ci95=interval((y == p).sum(), len(z)))
        for avg in ["macro", "micro", "weighted"] + (
            ["binary"] if len(classes) == 2 and c.positive in classes else []
        ):
            pr, re, f, _ = m.precision_recall_fscore_support(
                y,
                p,
                average=avg,
                zero_division=0,
                **({"pos_label": c.positive} if avg == "binary" else {}),
            )
            scores.update({avg + "_precision": pr, avg + "_recall": re, avg + "_f1": f})
        matrix = m.confusion_matrix(y, p, labels=classes)
        a.data.update(
            classes=classes,
            matrix=matrix,
            by_class=[
                dict(label=k, precision=pr, recall=re, f1=f, support=n)
                for k, pr, re, f, n in zip(
                    classes,
                    *m.precision_recall_fscore_support(
                        y, p, labels=classes, zero_division=0
                    ),
                    strict=True,
                )
            ],
        )
        errors = z[y != p]
        method = (
            "Paired labels, 95% Wilson accuracy interval under independent sampling."
        )
        limit = "Undefined precision/recall scored zero. Macro gives equal weight to each observed or predicted class."
        uncertain = y.nunique() < 2
    else:
        residual = y - p
        z["residual"] = residual
        ok = y.abs() > c.zero
        scores = dict(
            mae=m.mean_absolute_error(y, p),
            mse=m.mean_squared_error(y, p),
            rmse=m.root_mean_squared_error(y, p),
            r2=m.r2_score(y, p) if y.nunique() > 1 else None,
            mape_percent=(residual[ok] / y[ok]).abs().mean() * 100
            if ok.any()
            else None,
            excluded_percentage_rows=(~ok).sum(),
            mean_residual=residual.mean(),
        )
        errors = z.loc[residual.abs().sort_values(ascending=False).index]
        a.data["residuals"] = histogram(residual)
        a.data["segments"] = [
            dict(
                segment=str(k),
                n=len(v),
                mae=v.residual.abs().mean(),
                bias=v.residual.mean(),
            )
            for k, v in z.groupby(pd.qcut(p, 4, duplicates="drop"), observed=True)
        ]
        if len(z) >= 30 and p.nunique() > 2 and residual.abs().nunique() > 1:
            rho, pval = spearmanr(p, residual.abs())
            a.add(
                "Evaluation",
                "E.spread",
                "Residual spread",
                abs(rho) >= 0.3 and pval < c.alpha,
                {"rho": rho, "p": pval},
                f"|ρ| ≥ 0.3 and p < {c.alpha}",
                "Spearman rank test of absolute residual against prediction, independent pairs.",
                "Asymptotic p is approximate. Only monotone trends. Bias can mimic spread.",
                "Inspect residuals by prediction quantile.",
                len(z),
            )
        else:
            a.skip(
                "Evaluation",
                "E.spread",
                "Residual spread",
                "Need 30 variable residual pairs and varying predictions.",
                True,
                len(z),
            )
        method = "Actual minus predicted residuals on finite pairs. Exclude |actual| ≤ configured zero tolerance from MAPE."
        limit = "Large errors dominate RMSE. R² undefined for constant targets."
        uncertain = y.nunique() < 2
    a.data["errors"] = (
        errors.rename_axis("row").reset_index().head(200).to_dict("records")
    )
    a.data["error_rows"] = len(errors)
    a.data.setdefault("metrics", {}).update(scores)
    a.add(
        "Evaluation",
        "E.labels",
        "Prediction metrics",
        UNCLEAR if uncertain or len(z) < 20 else False,
        {**scores, "excluded": len(a.d) - len(z)},
        "20 pairs and target variation for descriptive review. No performance cutoff.",
        method,
        limit,
        "Review per-class or segment errors and sampling.",
        len(z),
    )


def fairness(a):
    c = a.c
    z = pairs(a.d, c)
    if not c.group or z.empty:
        return a.skip(
            "Fairness",
            "F.group",
            "Group performance",
            "Explicitly select a group and supply paired labels.",
        )
    z["group"] = a.d[c.group]
    z = z.dropna()
    if not 2 <= z.group.nunique() <= 30:
        return a.skip(
            "Fairness",
            "F.group",
            "Group performance",
            "Need 2–30 observed groups.",
            True,
            len(z),
        )
    cls = c.task == "classification"
    binary = (
        cls
        and len(set(z.actual) | set(z.predicted)) == 2
        and c.positive in set(z.actual)
    )
    rows = []
    for name, g in z.groupby("group", sort=False):
        y, p = g.actual, g.predicted
        row = dict(group=str(name), n=len(g), insufficient=len(g) < c.min_group)
        if cls:
            row.update(accuracy=(y == p).mean(), ci95=interval((y == p).sum(), len(y)))
            if binary:
                for key, v in [
                    ("selection", p),
                    ("tpr", p[y == c.positive]),
                    ("fpr", p[y != c.positive]),
                ]:
                    hits = (v == c.positive).sum()
                    row[key] = hits / len(v) if len(v) else None
                    row[key + "_n"] = len(v)
                    row[key + "_ci95"] = interval(hits, len(v))
                    if len(v) < c.min_group:
                        row["insufficient"] = True
        else:
            e = (y - p).abs()
            row.update(
                mae=e.mean(),
                ci95=t.interval(0.95, len(e) - 1, loc=e.mean(), scale=e.sem())
                if len(e) > 1 and e.std() > 0
                else None,
            )
        rows.append(row)
    a.data["groups"] = rows

    def gap(k):
        values = [r[k] for r in rows]
        return max(values) - min(values) if None not in values else None

    diffs = {"accuracy_gap": gap("accuracy")} if cls else {"mae_gap": gap("mae")}
    if binary:
        odds = [gap("tpr"), gap("fpr")]
        diffs.update(
            demographic_parity=gap("selection"),
            equalised_odds=max(odds) if None not in odds else None,
        )
    insufficient = any(r["insufficient"] for r in rows)
    a.add(
        "Fairness",
        "F.group",
        "Group performance",
        UNCLEAR if insufficient or not cls else max(diffs.values()) >= c.gap,
        dict(diffs, groups=rows),
        f"Rate gap ≥ {c.gap}, minimum denominator {c.min_group}. MAE descriptive only.",
        "Max minus min. Equalised odds uses larger TPR/FPR gap. Independent rows, marginal 95% Wilson or approximate t intervals.",
        "Unadjusted intervals. Small denominators restrict inference. No certification.",
        "Investigate sampling, label reliability and error costs.",
        len(z),
    )
    if not binary:
        a.skip(
            "Fairness",
            "F.odds",
            "Parity and odds",
            "Supply binary labels and explicit positive class.",
        )
