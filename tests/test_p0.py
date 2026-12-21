import numpy as np
import pandas as pd
import pytest
import sqlite3
import json
from audit_core import Config, run
from apps.api import main
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


def findings(result):
    return {f["id"]: f for f in result["findings"]}


def test_overlap():
    d = pd.DataFrame(dict(a=range(100), b=[None] * 50 + [2] * 50))
    c = Config(modules=["Leakage"])
    t = d.assign(a=[*range(50), *range(100, 150)])
    f = findings(run(d, c, t))["L.rows"]
    assert f["status"] == "issue detected" and f["evidence"]["evaluation_matches"] == 50
    assert f["evidence"]["evaluation_null_rows"] == 50
    assert (
        findings(run(d, c, t.fillna("nan")))["L.rows"]["evidence"]["evaluation_matches"]
        == 0
    )


def test_time_entity():
    t = pd.DataFrame(
        dict(date=["2024-01-01", "2024-01-10"] + [None] * 3, id=range(1, 6))
    )
    d = pd.DataFrame(
        dict(
            date=["2024-01-15", "2024-01-05T12:00:00Z", None, None, None],
            id=["1", "2", "3", "4", "X"],
        )
    )
    c = Config(time="date", entity="id", modules=["Leakage"])
    f = findings(run(d, c, t))
    assert f["L.time"]["n"] == 2 and f["L.time"]["evidence"]["evaluation_matches"] == 1
    assert f["L.groups"]["evidence"]["evaluation_matches"] == 4
    d.loc[1, "date"] = "bad"
    v = findings(run(d, c, t))["L.time"]
    assert (
        v["status"] == "inconclusive"
        and v["evidence"]["evaluation_parse_failures"] == 1
    )


def test_descriptive():
    d = pd.DataFrame(dict(y=[1] * 10 + [0] * 90, s=0.5))
    c = Config(
        target="y",
        prediction="p",
        probability="s",
        positive="1",
        modules=["Evaluation"],
    )
    a = run(d.assign(p=1 - d.y), c)
    assert a["data"]["metrics"]["average_precision"] == pytest.approx(0.1)
    assert a["data"]["curves"][0]["pr_auc_trapezoidal"] == pytest.approx(0.55)
    assert a["data"]["metrics"]["accuracy"] == 0
    assert all(f["status"] == "inconclusive" for f in a["findings"])
    b = run(
        d.assign(p=-d.y),
        Config(task="regression", target="y", prediction="p", modules=["Evaluation"]),
    )
    assert (
        b["data"]["metrics"]["r2"] < 0
        and findings(b)["E.labels"]["status"] == "inconclusive"
    )


def test_positive_sign():
    x = np.linspace(2, -2, 100)
    d = pd.DataFrame(dict(x=x, y=np.where(x > 0, "approve", "reject")))
    c = Config(positive="approve", target="y", adapter=True, modules=["Explainability"])
    r = run(d, c, d)
    b = r["data"]["benchmark"]
    assert b["output"] == "approve log odds" and b["coefficients"][0] > 0
    X = StandardScaler().fit_transform(x[:, None])
    clf = LogisticRegression().fit(X, x > 0)
    assert r["data"]["importance"][0]["local_shap"] == pytest.approx(
        clf.decision_function(X[:1])[0] - clf.decision_function(X).mean()
    )


def test_worker_environment(monkeypatch):
    for key in ["APPDATA", "USERPROFILE", "LOCALAPPDATA", "PRIVATE_TOKEN"]:
        monkeypatch.setenv(key, "example")
    env = main.worker_env()
    assert all(env[k] == "example" for k in ("APPDATA", "USERPROFILE", "LOCALAPPDATA"))
    assert "PRIVATE_TOKEN" not in env
    assert (
        main.process({"files": {"current": ["csv", "YQoxCg=="]}})["current"]["rows"]
        == 1
    )


@pytest.mark.parametrize("failure", ["insert", "submit"])
def test_slots(monkeypatch, failure):
    with main.database() as db:
        db.execute(
            "INSERT INTO workspaces VALUES(?,?,?,?,?,?,?,?)",
            (
                failure,
                "me",
                "fake",
                "",
                "{}",
                json.dumps({"current": {"rows": 3, "columns": ["x"]}}),
                "{}",
                main.time.time(),
            ),
        )
        if failure == "insert":
            db.execute(
                "CREATE TRIGGER fail BEFORE INSERT ON runs BEGIN SELECT RAISE(ABORT,'busy'); END"
            )

    def broken(*args):
        raise RuntimeError()

    monkeypatch.setattr(main.pool, "submit", broken)
    try:
        with pytest.raises((sqlite3.Error, RuntimeError)):
            main.start(failure, Config(), "me")
        for _ in range(6):
            assert main.slots.acquire(False)
        for _ in range(6):
            main.slots.release()
    finally:
        with main.database() as db:
            db.execute("DROP TRIGGER IF EXISTS fail")
            db.execute("DELETE FROM workspaces WHERE owner='me'")


def test_sweep(monkeypatch):
    attempts = []

    def fail_once():
        attempts.append(1)
        if len(attempts) == 1:
            raise sqlite3.OperationalError()
        raise StopIteration

    monkeypatch.setattr(main, "cleanup", fail_once)
    monkeypatch.setattr(main.time, "sleep", lambda n: None)
    with pytest.raises(StopIteration):
        main.sweeper()
    assert len(attempts) == 2
