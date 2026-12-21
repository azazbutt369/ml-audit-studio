import pandas as pd
import numpy as np
from sklearn.metrics import roc_auc_score, balanced_accuracy_score
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from .base import histogram, labels, numeric, UNCLEAR


def profile(a):
    d, c = a.d, a.c
    table = []
    for k, s in d.items():
        z = s.dropna()
        counts = z.value_counts()
        rule = c.rules.get(k)
        bad = 0
        if rule:
            x = labels(z)
            invalid = (
                ~x.isin(rule.allowed)
                if rule.allowed
                else pd.Series(False, index=z.index)
            )
            if rule.kind == "numeric":
                v = numeric(z)
                invalid |= v.isna()
                if rule.minimum is not None:
                    invalid |= v < rule.minimum
                if rule.maximum is not None:
                    invalid |= v > rule.maximum
            elif rule.kind == "datetime":
                invalid |= pd.to_datetime(
                    z, format="ISO8601", errors="coerce", utc=True
                ).isna()
            bad = int(invalid.sum())
        num = pd.api.types.is_numeric_dtype(s)
        if num:
            v = numeric(z).dropna().astype(float)
            lo, hi = v.quantile([0.25, 0.75])
            out = (
                int(((v < lo - 1.5 * (hi - lo)) | (v > hi + 1.5 * (hi - lo))).sum())
                if hi > lo
                else None
            )
        else:
            out = None
        table.append(
            dict(
                column=k,
                type=str(s.dtype),
                missing=int(s.isna().sum()),
                rate=s.isna().mean(),
                unique=len(counts),
                dominant=counts.iloc[0] / len(z) if len(z) else None,
                invalid=bad if rule else None,
                variants=0
                if num or not len(z)
                else len(counts) - labels(z).str.strip().str.casefold().nunique(),
                outliers=out,
                distribution=histogram(s),
            )
        )
    missing = d.isna()
    patterns = missing[missing.any(axis=1)].value_counts().head(10)
    a.data["columns"] = table
    a.data["patterns"] = [
        dict(
            columns=d.columns[list(v if isinstance(v, tuple) else [v])].tolist(), rows=n
        )
        for v, n in patterns.items()
    ]

    def flag(key, title, rows, ref, method, limit, step):
        a.add(
            "Quality",
            "Q." + key,
            title,
            bool(rows),
            {"affected": rows, "columns": len(rows)},
            ref,
            method,
            limit,
            step,
        )

    flag(
        "missing",
        "Missing values",
        {r["column"]: r["missing"] for r in table if r["rate"] > c.missing_limit},
        f"Missing fraction > {c.missing_limit}",
        "Count nulls per column. See patterns for joint absence.",
        "Mechanism of missingness unknown.",
        "Check collection and imputation by split.",
    )
    for key, title, cond, ref, limit in [
        (
            "dominant",
            "Low variation",
            lambda r: r["dominant"] is not None and r["dominant"] >= 0.99,
            "Mode ≥ 99% of observed rows",
            "Rare events may be meaningful.",
        ),
        (
            "variants",
            "Inconsistent categories",
            lambda r: r["variants"],
            "Any categories merged by trimming and case folding",
            "Case may carry meaning.",
        ),
        (
            "unique",
            "High cardinality",
            lambda r: r["type"] in ("object", "string") and r["unique"] > 0.9 * len(d),
            "Distinct text values > 90% of rows",
            "Identifiers may be intentional.",
        ),
        (
            "outliers",
            "Extreme numeric values",
            lambda r: r["outliers"],
            "Outside quartiles by > 1.5 × IQR when IQR > 0",
            "Skew and binary encodings can distort this screen.",
        ),
    ]:
        if key == "outliers" and not any(r[key] is not None for r in table):
            a.skip(
                "Quality",
                "Q." + key,
                title,
                "Provide numeric values with positive IQR.",
                True,
            )
        else:
            flag(
                key,
                title,
                {r["column"]: r[key] for r in table if cond(r)},
                ref,
                "Column-wise screen on observed values.",
                limit,
                "Review the flagged fields with the data owner.",
            )
    if c.rules:
        flag(
            "schema",
            "Schema violations",
            {r["column"]: r["invalid"] for r in table if r["invalid"]},
            "Any observed value outside configured type, range or allowed set",
            "Validate text as canonical labels, numbers by conversion, dates as ISO 8601. Nulls excluded.",
            "Nulls are checked separately.",
            "Correct upstream validation.",
        )
    else:
        a.skip(
            "Quality",
            "Q.schema",
            "Schema violations",
            "Declare type and domain rules in settings.",
        )
    for near in [False, True]:
        x = d.copy()
        if near:
            for k in x:
                if pd.api.types.is_numeric_dtype(x[k]):
                    v = x[k].astype(float)
                    spread = v.quantile(0.75) - v.quantile(0.25)
                    if spread > 0:
                        x[k] = ((v - v.median()) / spread).round(
                            5 if len(x.columns) == 1 else 3
                        )
                else:
                    x[k] = x[k].astype("string").str.strip().str.casefold()
        count = int(x.duplicated().sum()) - (int(d.duplicated().sum()) if near else 0)
        a.add(
            "Quality",
            "Q.near" if near else "Q.duplicate",
            "Near duplicates" if near else "Duplicate records",
            count > 0,
            {"extra_rows": count},
            "Any additional row",
            "Median-centered IQR grid (0.001 IQR, 0.00001 for one field, exact at zero IQR). Trim and case-fold text. Subtract exact repeats."
            if near
            else "Exact row equality after parsing, excluding first occurrence.",
            "Repeats may be legitimate. Grid boundaries can split close values.",
            "Verify record identifiers and acquisition times.",
        )
    if c.task == "classification" and c.target and d[c.target].count():
        counts = labels(d[c.target].dropna()).value_counts()
        a.add(
            "Quality",
            "Q.balance",
            "Class imbalance",
            len(counts) < 2 or counts.min() / counts.sum() < 0.1,
            {"counts": counts.head(30).to_dict(), "classes": len(counts)},
            "Single class or smallest share < 10%",
            "Observed target frequencies, top 30 shown.",
            "Prevalence depends on sampling.",
            "Check stratification and macro metrics.",
            counts.sum(),
        )
    else:
        a.skip(
            "Quality",
            "Q.balance",
            "Class imbalance",
            "Select a classification target with observed labels.",
        )


def association(x, y, c):
    """No arbitrary ordering for nominal targets or singleton category memorization."""
    out = {}
    continuous = pd.api.types.is_numeric_dtype(x)
    if c.task == "regression":
        v = numeric(y)
        if continuous and not v.isna().any() and v.nunique() > 1:
            for name in ("pearson", "spearman"):
                out[name] = abs(x.astype(float).corr(v.astype(float), method=name))
        return out
    y = labels(y)
    counts = y.value_counts()
    if not 2 <= len(counts) <= 30:
        return out
    if continuous and counts.min() >= 5:
        if len(counts) == 2:
            auc = roc_auc_score(y == counts.index[0], x)
            out["direction_free_auc"] = max(auc, 1 - auc)
        else:
            ranges = x.groupby(y).agg(["min", "max"]).sort_values("min")
            if np.all(ranges["min"].values[1:] > ranges["max"].values[:-1]):
                out["disjoint_class_ranges"] = 1.0
            else:
                cv = StratifiedKFold(5, shuffle=True, random_state=c.seed)
                pred = cross_val_predict(
                    DecisionTreeClassifier(
                        max_leaf_nodes=2 * len(counts),
                        min_samples_leaf=3,
                        random_state=c.seed,
                    ),
                    x.to_numpy()[:, None],
                    y,
                    cv=cv,
                )
                out["cv_balanced_accuracy"] = balanced_accuracy_score(y, pred)
    if x.nunique() <= len(x) // 2:
        # The true label must still be the unique mode after removing this observation.
        codes = pd.factorize(x)[0]
        targets = pd.factorize(y)[0]
        table = np.zeros((codes.max() + 1, len(counts)), dtype=int)
        np.add.at(table, (codes, targets), 1)
        own = table[codes, targets]
        maxima = table.max(axis=1)[codes]
        runner = np.partition(table, -2, axis=1)[:, -2][codes]
        correct = (own == maxima) & (own - 1 > runner)
        out["loo_balanced_accuracy"] = float(
            pd.Series(correct).groupby(targets).mean().mean()
        )
    return out


def leakage(a):
    c, d, t = a.c, a.d, a.train
    for key, title, cols in [
        ("rows", "Train and evaluation overlap", a.features),
        ("groups", "Shared entities", [c.entity]),
        ("time", "Temporal overlap", [c.time]),
    ]:
        if t is None or not cols or not set(cols) <= set(t):
            a.skip(
                "Leakage",
                "L." + key,
                title,
                "Supply training data and matching " + key + " columns.",
            )
            continue
        x, y = d[cols], t[cols]
        evidence = {
            "evaluation_null_rows": int(x.isna().any(axis=1).sum()),
            "training_null_rows": int(y.isna().any(axis=1).sum()),
        }
        if key == "time":

            def dates(frame, role, evidence=evidence):
                raw = frame[c.time]
                parsed = pd.to_datetime(
                    raw, format="ISO8601", utc=True, errors="coerce"
                )
                evidence[role + "_parse_failures"] = int(
                    (raw.notna() & parsed.isna()).sum()
                )
                return parsed.dropna()

            x, y = dates(x, "evaluation"), dates(y, "training")
            hits = int((x <= y.max()).sum())
            method = "ISO 8601, naive values assumed UTC. Evaluation time ≤ latest training time."
        elif key == "groups":
            x, y = [labels(frame[c.entity].dropna()).str.strip() for frame in (x, y)]
            x, y = x[x != ""], y[y != ""]
            hits = int(x.isin(y).sum())
            method = "Trimmed entity labels, integer-valued numbers as decimal integers. Leading zeros in text preserved."
        else:
            # Factorize jointly. Code -1 is reserved for missingness, never a data token.
            codes = pd.concat([x, y], ignore_index=True).apply(
                lambda col: pd.factorize(labels(col).where(col.notna()))[0]
            )
            index = pd.MultiIndex.from_frame(codes)
            hits = int(index[: len(x)].isin(index[len(x) :]).sum())
            method = "Feature tuple membership with matched null positions and canonical numeric labels. Count each evaluation row once."
        incomplete = len(x) != len(d) or len(y) != len(t) or not len(x) or not len(y)
        a.add(
            "Leakage",
            "L." + key,
            title,
            True if hits else UNCLEAR if incomplete else False,
            {"evaluation_matches": hits, "training_rows": len(y), **evidence},
            "Any match. Incomplete identifiers or dates preclude a negative result.",
            method,
            "Shared values, especially all-null tuples, can occur by chance. Matches warrant review.",
            "Check timing, missing values and intended split unit.",
            len(x),
        )
    for k in a.features if c.target else []:
        z = d[[k, c.target]].dropna()
        x, y = z[k], z[c.target]
        if len(z) < 20 or min(x.nunique(), y.nunique()) < 2:
            a.skip(
                "Leakage",
                "L.signal." + k,
                k + " · target association",
                "Need 20 paired rows and variation.",
                True,
                len(z),
            )
            continue
        evidence = association(x, y, c)
        score = max(evidence.values(), default=None)
        if score is None:
            a.skip(
                "Leakage",
                "L.signal." + k,
                k + " · target association",
                "Need repeated categories or numeric input and adequate target support.",
                True,
                len(z),
            )
            continue
        method = "Maximum of applicable univariate screens. Absolute correlations, direction-free binary AUC, exact class separation or stratified out-of-fold balanced accuracy, and leave-one-out categorical balanced accuracy."
        a.add(
            "Leakage",
            "L.signal." + k,
            k + " · target association",
            score >= c.association if np.isfinite(score) else UNCLEAR,
            {"association": score, **evidence},
            f"≥ {c.association}",
            method + " on complete pairs.",
            "Association cannot establish leakage or timing. Exploratory across features. Legitimate predictors may trigger and rare levels may be missed.",
            "Verify when this field became available.",
            len(z),
        )
    if not c.target or not a.features:
        a.skip(
            "Leakage", "L.signal", "Target association", "Select features and a target."
        )
    for key, value, risk in [
        ("Preprocessing", c.preprocessing, c.preprocessing == "before split"),
        (
            "Validation strategy",
            c.strategy,
            c.strategy == "random" and bool(c.time or c.entity),
        ),
    ]:
        a.add(
            "Leakage",
            "L." + key.split()[0],
            key,
            UNCLEAR
            if value == "unknown"
            or (value == "temporal" and not c.time)
            or (value == "group" and not c.entity)
            else risk,
            {"declared": value},
            "Pre-split fitting or random split with entity/time structure",
            "Check user declaration against roles.",
            "Pipeline code and deployment assumptions unverified.",
            "Review fit boundaries, timestamps and group independence.",
        )
