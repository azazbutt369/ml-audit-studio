import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from .base import labels, numeric, UNCLEAR


def adapter(a):
    c, d, t = a.c, a.d, a.train
    cols = a.features
    cls = c.task == "classification"

    def skip(reason):
        for mod in ["Explainability", "Robustness"]:
            if mod in c.modules:
                a.skip(mod, mod[0] + ".adapter", "Linear benchmark", reason)

    if (
        not c.adapter
        or t is None
        or not c.target
        or not cols
        or not set([*cols, c.target]) <= set(t)
    ):
        return skip(
            "Enable the linear benchmark and provide matching training features and a target."
        )
    x = t[cols].apply(numeric)
    z = d[cols].apply(numeric)
    if (
        any((v.isna() & raw[cols].notna()).any().any() for v, raw in [(x, t), (z, d)])
        or x.isna().all().any()
    ):
        return skip("Select numeric features with observed training values.")
    y = t[c.target] if cls else numeric(t[c.target])
    test = d[c.target] if cls else numeric(d[c.target])
    x = x[y.notna()].astype(float)
    y = y.dropna()
    if (
        len(y) < 20
        or y.nunique() < 2
        or (cls and y.nunique() != 2)
        or x.isna().all().any()
    ):
        return skip(
            "Need 20 labelled training rows, variation, and binary classes or regression."
        )
    if cls:
        y = labels(y)
        test = labels(test).where(test.notna())
        if not set(test.dropna()) <= set(y):
            return skip("Evaluation labels must match training classes.")
        positive = c.positive or sorted(set(y))[-1]
        if y.nunique() != 2 or positive not in set(y):
            return skip("Choose a positive label from the two training classes.")
        y = y.eq(positive).astype(int)
        test = test.eq(positive).astype(float).where(test.notna())
    median = x.median()
    scaler = StandardScaler()
    X = scaler.fit_transform(x.fillna(median))
    model = LogisticRegression(max_iter=1000, random_state=c.seed) if cls else Ridge()
    model.fit(X, y)
    if cls and model.n_iter_[0] >= 1000:
        return skip(
            "Benchmark optimizer did not converge. Review scales and collinearity."
        )
    Z = scaler.transform(z.fillna(median))
    details = dict(
        model="LogisticRegression" if cls else "Ridge",
        training_n=len(y),
        features=cols,
        medians=median.to_dict(),
        means=scaler.mean_,
        scales=scaler.scale_,
        coefficients=model.coef_.ravel(),
        intercept=float(np.ravel(model.intercept_)[0]),
        output=positive + " log odds" if cls else "response",
    )
    a.data["benchmark"] = details
    eligible = test.notna().to_numpy()
    truth = test.dropna().to_numpy()

    def loss(M):
        pred = model.predict(M[eligible])
        return float((pred != truth).mean() if cls else np.abs(pred - truth).mean())

    baseline = loss(Z) if len(truth) else None
    if "Explainability" in c.modules:
        shap = (Z - X.mean(0)) * model.coef_.ravel()
        rows = []
        rng = np.random.default_rng(c.seed)
        for j, col in enumerate(cols):
            changes = []
            if len(truth):
                for _ in range(5):
                    pert = Z.copy()
                    pert[eligible, j] = rng.permutation(Z[eligible, j])
                    changes.append(loss(pert) - baseline)
            rows.append(
                dict(
                    feature=col,
                    mean_abs_shap=np.abs(shap[:, j]).mean(),
                    local_shap=shap[c.local_row, j],
                    permutation_sd=np.std(changes, ddof=1) if changes else None,
                    permutation_loss=np.mean(changes) if changes else None,
                )
            )
        a.data["importance"] = rows
        a.add(
            "Explainability",
            "X.linear",
            "Linear benchmark attribution",
            UNCLEAR,
            dict(
                row=c.local_row,
                base=details["intercept"] + float(X.mean(0) @ model.coef_.ravel()),
                output=details["output"],
                features=rows,
                permutation_n=len(truth),
            ),
            "Descriptive, no causal threshold",
            "Exact interventional linear SHAP against standardized training means. Mean loss increase over five independent column shuffles when labels exist.",
            "Correlated features can make substitutions unrealistic. Explains only the fitted benchmark.",
            "Compare signs with domain knowledge and assess stability.",
        )
    if "Robustness" in c.modules:
        if not len(truth):
            return a.skip(
                "Robustness",
                "R.stress",
                "Benchmark stress",
                "Provide current ground truth.",
            )
        seeds = [c.seed + i for i in range(5)]
        base = baseline
        rows = []

        segments = []
        masks = {}
        if c.group and 2 <= d[c.group].nunique() <= 30:
            raw = d.loc[eligible, c.group]
            group = labels(raw).where(raw.notna())
            masks = {
                str(k): group.eq(k).fillna(False).to_numpy(bool)
                for k in group.dropna().unique()
            }

        def row_loss(m):
            result = model.predict(m[eligible])
            return (result != truth).astype(float) if cls else np.abs(result - truth)

        original = row_loss(Z)

        def scenario(name, errors):
            def stats(before, values):
                after = values.mean()
                return dict(
                    scenario=name,
                    baseline=before,
                    loss=after,
                    degradation=after - before,
                    loss_sd=values.std(ddof=1) if len(values) > 1 else None,
                    repeats=len(values),
                )

            for key, subset in masks.items():
                segments.append(
                    dict(
                        group=key,
                        n=subset.sum(),
                        insufficient=subset.sum() < c.min_group,
                        **stats(
                            original[subset].mean(), errors[:, subset].mean(axis=1)
                        ),
                    )
                )
            rows.append(stats(base, errors.mean(axis=1)))

        masked, noisy = [], []
        fill = scaler.transform(median.to_frame().T)
        for seed in seeds:
            rng = np.random.default_rng(seed)
            masked.append(row_loss(np.where(rng.random(Z.shape) < c.stress, fill, Z)))
            noisy.append(row_loss(Z + rng.normal(0, c.stress, Z.shape)))
        scenario("Random masking", np.array(masked))
        scenario("Gaussian noise", np.array(noisy))
        for j, col in enumerate(cols):
            for sign in (1, -1):
                pert = Z.copy()
                pert[:, j] += sign * c.stress
                scenario(
                    ("Shift + " if sign == 1 else "Shift - ") + col,
                    row_loss(pert)[None, :],
                )
        a.data["stress"] = rows
        if segments:
            a.data["stress_groups"] = segments
            a.add(
                "Robustness",
                "R.groups",
                "Group sensitivity",
                UNCLEAR,
                {
                    "group": c.group,
                    "results_ref": "data.stress_groups",
                    "group_count": len(masks),
                    "largest_loss_increase": max(x["degradation"] for x in segments),
                },
                f"Descriptive only, flag groups below {c.min_group} rows.",
                "Recalculate paired benchmark losses by observed group for each scenario.",
                "Five random replicates, deterministic shifts. Estimates in small groups are unstable.",
                "Inspect group sizes and repeat with new seeds.",
                sum(v.sum() for v in masks.values()),
            )
        a.add(
            "Robustness",
            "R.stress",
            "Benchmark stress",
            UNCLEAR,
            dict(
                loss="error rate" if cls else "MAE",
                seed=c.seed,
                seeds=seeds,
                level=c.stress,
                results=rows,
            ),
            "Descriptive changes against unperturbed benchmark",
            "PCG64 row-major Bernoulli replacement by training median, then independent Gaussian noise and single-column ± shifts in training SD units. Each scenario starts from baseline.",
            "Sample SD describes simulation variability only. Synthetic perturbations may violate dependencies. Applies only to the benchmark.",
            "Assess realistic disturbances and repeat under other seeds.",
            len(truth),
        )
