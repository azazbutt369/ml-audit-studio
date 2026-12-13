from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import platform
import numpy as np
import pandas as pd
from .base import Config as Config, Audit, ALL
from .profile import profile, leakage
from .evaluation import evaluate, fairness
from .drift import drift
from .adapter import adapter


def clean(x):
    if isinstance(x, np.ndarray):
        return clean(x.tolist())
    if isinstance(x, np.generic):
        return clean(x.item())
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, float) and not np.isfinite(x):
        return None
    return x


def run(current, config, train=None, reference=None):
    invalid = {}

    def sanitize(frame, role):
        if frame is None:
            return None
        safe = frame.replace([np.inf, -np.inf], np.nan)
        counts = (safe.isna() & frame.notna()).sum()
        if counts.any():
            invalid[role] = counts[counts > 0].to_dict()
        return safe

    a = Audit(
        sanitize(current, "current"),
        config,
        sanitize(train, "train"),
        sanitize(reference, "reference"),
    )
    if invalid:
        a.add(
            "Quality",
            "Q.nonfinite",
            "Non-finite values",
            True,
            invalid,
            "Any numeric infinity",
            "Count signed infinities by role and column, treat as missing in all modules.",
            "Input fingerprints retain original values. Counts may overlap missingness.",
            "Inspect overflow and source units.",
        )
    inputs = {}
    for name, d in [("current", current), ("train", train), ("reference", reference)]:
        if d is None:
            continue
        if not len(d) or not d.columns.is_unique:
            raise ValueError("Invalid table")
        digest = sha256(repr(list(d.dtypes.astype(str).items())).encode())
        digest.update(pd.util.hash_pandas_object(d, index=False).values.tobytes())
        inputs[name] = dict(
            rows=len(d), columns=len(d.columns), sha256=digest.hexdigest()
        )
    for mod, fn in zip(
        ALL[:5], [profile, leakage, evaluate, drift, fairness], strict=True
    ):
        if mod in config.modules:
            fn(a)
    if set(config.modules) & set(ALL[5:]):
        adapter(a)
    return clean(
        dict(
            timestamp=datetime.now(timezone.utc).isoformat(),
            inputs=inputs,
            config=config.model_dump(),
            features=a.features,
            versions=dict(
                python=platform.python_version(),
                engine="1.1.0",
                **{k: version(k) for k in ["numpy", "pandas", "scikit-learn", "scipy"]},
            ),
            findings=a.findings,
            data=a.data,
            definitions={
                "accuracy": "Correct / complete pairs. Precision = TP / predicted positives. Recall = TP / actual positives. F1 = harmonic mean. Micro pools decisions, weighted uses support.",
                "probabilities": "ROC integrates TPR over FPR. Average precision weights precision by recall increments. PR trapezoids interpolate linearly and may overstate performance with ties. Log loss is mean negative log true probability clipped at machine epsilon. Brier is mean squared binary error or summed squared multiclass error per row.",
                "regression": "MAE averages absolute errors. MSE averages squares, RMSE is its root. R² = 1 − SSE / centered total squares. MAPE averages eligible absolute relative errors × 100. WAPE divides total absolute error by total absolute target × 100 (null if zero denominator). sMAPE averages 200 × |error|/(|target|+|prediction|), counting 0/0 as zero.",
                "fairness": "Selection is predicted positive fraction. TPR and FPR condition on positives and negatives respectively. Parity compares selection rates.",
                "evidence": "IDs reference checks. n is current sample size unless indicated. Descriptive metrics have no acceptance rule and remain inconclusive. Unselected modules are not tested.",
            },
        )
    )
