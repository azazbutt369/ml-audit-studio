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
        output=str(model.classes_[1]) + " log odds" if cls else "response",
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
        rng = np.random.default_rng(c.seed)
        mask = rng.random(Z.shape) < c.stress
        noisy = Z + rng.normal(0, c.stress, Z.shape)
        base = baseline
        rows = []

        segments = []
        masks = {}
        if c.group and 2 <= d[c.group].nunique() <= 30:
            group = d.loc[eligible, c.group]
            masks = {str(k): group.eq(k).to_numpy() for k in group.dropna().unique()}

        def row_loss(m):
            result = model.predict(m[eligible])
            return (result != truth).astype(float) if cls else np.abs(result - truth)

        original = row_loss(Z)

        def scenario(name, m):
            errors = row_loss(m)
            value = float(errors.mean())
            for key, subset in masks.items():
                before = original[subset].mean()
                after = errors[subset].mean()
                segments.append(
                    dict(
                        scenario=name,
                        group=key,
                        n=subset.sum(),
                        insufficient=subset.sum() < c.min_group,
                        baseline=before,
                        loss=after,
                        degradation=after - before,
                    )
                )
            rows.append(
                dict(scenario=name, baseline=base, loss=value, degradation=value - base)
            )

        scenario(
            "Random masking", np.where(mask, scaler.transform(median.to_frame().T), Z)
        )
        scenario("Gaussian noise", noisy)
        for j, col in enumerate(cols):
            pert = Z.copy()
            pert[:, j] += c.stress
            scenario("Shift " + col, pert)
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
                "One realization, estimates in small groups are unstable.",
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
                level=c.stress,
                results=rows,
            ),
            "Descriptive changes against unperturbed benchmark",
            "PCG64 row-major Bernoulli replacement by training median, then independent Gaussian noise and single-column positive shifts in training SD units. Each scenario starts from baseline.",
            "One realization. Synthetic perturbations may violate dependencies. Applies only to the benchmark.",
            "Assess realistic disturbances and repeat under other seeds.",
            len(truth),
        )
