from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
import numpy as np
import pandas as pd
from scipy.stats import binomtest

Module = Literal[
    "Quality",
    "Leakage",
    "Evaluation",
    "Drift",
    "Fairness",
    "Explainability",
    "Robustness",
]
ALL = [
    "Quality",
    "Leakage",
    "Evaluation",
    "Drift",
    "Fairness",
    "Explainability",
    "Robustness",
]
ISSUE = "issue detected"
PASS = "no issue detected"
SKIP = "not tested"
UNCLEAR = "inconclusive"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_max_length=256)
    kind: Literal["numeric", "text", "datetime"]
    minimum: float | None = None
    maximum: float | None = None
    allowed: list[str] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def bounds(self):
        if (
            self.minimum is not None
            and self.maximum is not None
            and self.minimum > self.maximum
        ):
            raise ValueError("Inverted range")
        return self


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_max_length=128)
    task: Literal["classification", "regression"] = "classification"
    target: str = ""
    prediction: str = ""
    probability: str = ""
    positive: str = ""
    probabilities: dict[str, str] = Field(default_factory=dict, max_length=30)
    group: str = ""
    entity: str = ""
    time: str = ""
    features: list[str] = Field(default_factory=list, max_length=60)
    rules: dict[str, Rule] = Field(default_factory=dict, max_length=60)
    modules: list[Module] = Field(
        default_factory=lambda: ALL.copy(), min_length=1, max_length=7
    )
    strategy: Literal["unknown", "random", "temporal", "group"] = "unknown"
    preprocessing: Literal["unknown", "training only", "before split"] = "unknown"
    adapter: bool = False
    missing_limit: float = Field(0.05, ge=0, le=1)
    association: float = Field(0.98, gt=0, le=1)
    min_group: int = Field(30, ge=5, le=10000)
    gap: float = Field(0.1, gt=0, le=1)
    effect: float = Field(0.15, gt=0, le=1)
    alpha: float = Field(0.05, gt=0, le=0.2)
    threshold: float = Field(0.5, ge=0, le=1)
    stress: float = Field(0.15, gt=0, le=0.8)
    seed: int = Field(42, ge=0, lt=2**31)
    local_row: int = Field(0, ge=0)
    zero: float = Field(1e-8, gt=0)

    def validate_data(self, d):
        roles = [
            v
            for v in [
                self.target,
                self.prediction,
                self.probability,
                *self.probabilities.values(),
            ]
            if v
        ]
        cols = (
            roles
            + [v for v in [self.time, self.entity, self.group] if v]
            + self.features
            + list(self.rules)
        )
        if (
            set(cols) - set(d)
            or len(set(roles + self.features)) != len(roles + self.features)
            or (self.probabilities and self.probability)
            or any(not k or not v for k, v in self.probabilities.items())
            or len(set(self.modules)) != len(self.modules)
            or (self.group and self.group in roles)
        ):
            raise ValueError("Check column assignments and repeated roles")
        if self.task == "regression" and (self.probability or self.probabilities):
            raise ValueError("Regression does not use probabilities")
        if self.local_row >= len(d):
            raise ValueError("Local row out of range")
        return self.features or [
            k for k in d if k not in roles + [self.group, self.time, self.entity]
        ]


def labels(x):
    return x.map(
        lambda v: (
            str(int(v))
            if isinstance(v, float) and np.isfinite(v) and v.is_integer()
            else str(v)
        )
    )


def numeric(x):
    return pd.to_numeric(x, errors="coerce").replace([np.inf, -np.inf], np.nan)


def interval(hits, n):
    if not n:
        return None
    ci = binomtest(int(hits), int(n)).proportion_ci(method="wilson")
    return [ci.low, ci.high]


def histogram(s):
    z = s.dropna()
    if not len(z):
        return {}
    if pd.api.types.is_numeric_dtype(z) and z.nunique() > 12:
        a, b = np.histogram(z.astype(float), bins=16)
        return dict(counts=a, edges=b)
    return dict(top=labels(z).value_counts().head(12).to_dict())


class Audit:
    def __init__(self, d, c, train=None, reference=None):
        self.d = d.reset_index(drop=True)
        self.c = c
        self.train = train
        self.ref = reference
        self.features = c.validate_data(d)
        self.data = {}
        self.findings = []

    def add(
        self,
        module,
        key,
        title,
        state,
        evidence,
        threshold,
        method,
        limits,
        next_step,
        n=None,
    ):
        status = state if isinstance(state, str) else ISSUE if state else PASS
        self.findings.append(
            dict(
                id=key,
                module=module,
                title=title,
                status=status,
                evidence=evidence,
                reference=threshold,
                n=len(self.d) if n is None else int(n),
                method=method,
                limitations=limits,
                next_step=next_step,
            )
        )

    def skip(self, module, key, title, reason, uncertain=False, n=None):
        self.add(
            module,
            key,
            title,
            UNCLEAR if uncertain else SKIP,
            {"reason": reason},
            "Prerequisite unavailable",
            "Check input eligibility before calculation.",
            "No conclusion can be drawn.",
            reason,
            n,
        )
