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
    a = Audit(current, config, train, reference)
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
                engine="1.0.0",
                **{k: version(k) for k in ["numpy", "pandas", "scikit-learn", "scipy"]},
            ),
            findings=a.findings,
            data=a.data,
            definitions={
                "accuracy": "Correct / complete pairs. Precision = TP / predicted positives. Recall = TP / actual positives. F1 = harmonic mean. Micro pools decisions, weighted uses support.",
                "probabilities": "ROC integrates TPR over FPR. PR integrates precision over recall. Log loss is mean negative log true probability clipped at machine epsilon. Brier is mean squared binary error or summed squared multiclass error per row.",
                "regression": "MAE averages absolute errors. MSE averages squares, RMSE is its root. R² = 1 − SSE / centered total squares. MAPE averages eligible absolute relative errors × 100.",
                "fairness": "Selection is predicted positive fraction. TPR and FPR condition on positives and negatives respectively. Parity compares selection rates.",
                "evidence": "IDs reference checks. n is current sample size unless indicated. Descriptive eligibility passes imply no quality guarantee. Unselected modules are not tested.",
            },
        )
    )
