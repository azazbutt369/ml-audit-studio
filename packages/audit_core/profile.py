import pandas as pd
import numpy as np
from sklearn.metrics import normalized_mutual_info_score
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
                invalid |= pd.to_datetime(z, errors="coerce", utc=True).isna()
            elif not pd.api.types.is_object_dtype(
                s
            ) and not pd.api.types.is_string_dtype(s):
                invalid[:] = True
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
            "Apply declared rules to non-null values.",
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
                    x[k] = x[k].round(2)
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
            "Round numbers to 2 decimals, trim and case-fold text, exclude exact repeats."
            if near
            else "Exact row equality after parsing, excluding first occurrence.",
            "Repeats may be legitimate.",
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
        x, y = d[cols].dropna(), t[cols].dropna()
        if key == "time":
            x, y = [
                pd.to_datetime(v[c.time], utc=True, errors="coerce").dropna()
                for v in [x, y]
            ]
        if not len(x) or not len(y):
            a.skip(
                "Leakage",
                "L." + key,
                title,
                "Supply complete comparable values.",
                True,
                0,
            )
            continue
        if key == "time":
            hits = (x <= y.max()).sum()
        else:
            hits = pd.MultiIndex.from_frame(x).isin(pd.MultiIndex.from_frame(y)).sum()
        a.add(
            "Leakage",
            "L." + key,
            title,
            hits > 0,
            {"evaluation_matches": hits, "training_rows": len(y)},
            "Any match",
            "Evaluation time ≤ latest training time (UTC)."
            if key == "time"
            else "Exact membership of complete keys.",
            "Overlap may be expected. Check intended deployment unit.",
            "Rebuild a disjoint split if appropriate.",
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
        if (
            pd.api.types.is_numeric_dtype(x)
            and pd.api.types.is_numeric_dtype(y)
            and (c.task == "regression" or y.nunique() == 2)
        ):
            score = abs(x.corr(y))
            method = "Absolute Pearson correlation"
        elif (
            c.task == "classification"
            and x.nunique() <= len(x) / 4
            and y.nunique() <= 30
        ):
            score = normalized_mutual_info_score(labels(x), labels(y))
            method = "Normalized mutual information"
        else:
            a.skip(
                "Leakage",
                "L.signal." + k,
                k + " · target association",
                "Check high-cardinality or mixed fields with domain review.",
                True,
                len(z),
            )
            continue
        a.add(
            "Leakage",
            "L.signal." + k,
            k + " · target association",
            score >= c.association if np.isfinite(score) else UNCLEAR,
            {"association": score},
            f"≥ {c.association}",
            method + " on complete pairs.",
            "Association cannot establish leakage or timing.",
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
