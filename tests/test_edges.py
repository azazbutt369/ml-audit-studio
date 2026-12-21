import json
from pathlib import Path
import io
import numpy as np
import pandas as pd
import httpx
import pytest
from audit_core import Config, run
from apps.api.ingest import parse
from apps.chatgpt import server


def test_nulls_and_imbalanced_fairness():
    d = parse(b"text,number,flag\n,1,\n,2,1\n", "csv")
    r = run(d, Config(modules=["Quality"]))
    assert r["data"]["columns"][0]["missing"] == 2
    assert len(r["data"]["patterns"]) == 2
    d = pd.DataFrame(dict(y=[1, 0] * 50, p=[1, 0] * 50, g=[0] * 50 + [1] * 50))
    d.loc[:49, "y"] = 0
    f = run(
        d,
        Config(
            target="y", prediction="p", group="g", positive="1", modules=["Fairness"]
        ),
    )["findings"][0]
    # Accuracy has a supported 50-point gap even though conditional rates lack support.
    assert f["status"] == "issue detected" and f["evidence"]["equalised_odds"] is None
    assert f["evidence"]["bounds"]["accuracy"]["lower"] > 0.1


def test_group_stress_and_regression():
    d = pd.DataFrame(
        dict(
            y=np.arange(100), p=2 * np.arange(100), x=np.arange(100), g=["a", "b"] * 50
        )
    )
    result = run(
        d,
        Config(
            target="y",
            prediction="p",
            features=["x"],
            task="regression",
            group="g",
            modules=["Fairness", "Robustness"],
            adapter=True,
        ),
        train=d.assign(x=d.x - 100, y=d.y - 100),
    )
    assert result["data"]["groups"][0]["mae"] == 49
    assert len(result["data"]["stress_groups"]) == 8
    assert all(r["n"] == 50 for r in result["data"]["stress_groups"])


def test_no_model_or_predictions():
    d = pd.DataFrame(dict(x=["red", "blue"] * 50, y=["yes", "no"] * 50))
    r = run(d, Config(target="y", adapter=True), train=d.copy())
    assert "metrics" not in r["data"] and "stress" not in r["data"]
    assert (
        next(i for i in r["findings"] if i["id"] == "L.signal.x")["status"]
        == "issue detected"
    )


def test_reject_formulas():
    b = io.BytesIO()
    pd.DataFrame(dict(x=["=1+1"])).to_excel(b, index=False, engine="openpyxl")
    with pytest.raises(ValueError):
        parse(b.getvalue(), "xlsx")


real_dns = server.socket.getaddrinfo


def fake_dns(host, *args, **kwargs):
    if host == "files.example.org":
        return [(None, None, None, None, ("93.184.216.34", 443))]
    return real_dns(host, *args, **kwargs)


def test_attachment_transport(monkeypatch):
    monkeypatch.setattr(server.socket, "getaddrinfo", fake_dns)
    monkeypatch.setenv("MCP_FILE_HOSTS", "files.example.org")

    class Stream(httpx.SyncByteStream):
        def __iter__(self):
            yield b"x,y\n1,2"

    monkeypatch.setattr(
        httpx.HTTPTransport,
        "handle_request",
        lambda self, request: httpx.Response(200, stream=Stream()),
    )
    file = {
        "file_id": "f1",
        "download_url": "https://files.example.org/authorized",
        "mime_type": "text/csv",
    }
    assert server.download(file) == ("dataset.csv", b"x,y\n1,2")
    with pytest.raises(ValueError):
        server.download(
            {**file, "download_url": "https://files.example.org@evil.test/x"}
        )
    with pytest.raises(ValueError):
        server.route("../bad")


def test_all_examples_use_ingestion_path():
    root = Path("sample_data")
    for key, item in json.loads((root / "catalog.json").read_text()).items():
        result = run(
            **{
                k: parse((root / v).read_bytes(), "csv")
                for k, v in item["files"].items()
            },
            config=Config(**item["config"]),
        )
        observed = {
            f["id"] for f in result["findings"] if f["status"] == "issue detected"
        }
        assert set(item["expected"]) <= observed, key
        if key == "binary":
            assert not observed


def test_mcp_import_with_authorized_file(live, monkeypatch):
    from contextlib import contextmanager

    monkeypatch.setattr(server.socket, "getaddrinfo", fake_dns)
    monkeypatch.setenv("MCP_FILE_HOSTS", "files.example.org")

    class Body(httpx.SyncByteStream):
        def __iter__(self):
            yield b"y,p\n1,1\n0,1\n1,0"

    @contextmanager
    def authorized(*args, **kwargs):
        assert kwargs["follow_redirects"] is False
        assert args[2].host == "93.184.216.34"
        assert (
            kwargs["extensions"]["sni_hostname"]
            == kwargs["headers"]["Host"]
            == "files.example.org"
        )
        yield httpx.Response(200, request=httpx.Request("GET", args[2]), stream=Body())

    monkeypatch.setattr(httpx.Client, "stream", authorized)
    monkeypatch.setattr(
        server,
        "private_key",
        type("Identity", (), {"get": lambda self: "unittest" * 6})(),
    )
    w = server.import_dataset(
        {
            "file_id": "1",
            "file_name": "audit.csv",
            "download_url": "https://files.example.org/review",
        }
    )
    assert w["info"]["current"]["rows"] == 3
    assert w["id"] in {row["id"] for row in server.list_workspaces()["workspaces"]}
    a = server.run_audit(
        w["id"], {"modules": ["Evaluation"], "target": "y", "prediction": "p"}
    )
    assert a["metrics"]["accuracy"] == pytest.approx(1 / 3)
    report = server.report_summary(w["id"], a["run_id"])
    assert "checks" in report
    assert server.inspect_finding(w["id"], a["run_id"], "E.labels")["n"] == 3
    assert server.compare_runs(w["id"], a["run_id"], a["run_id"])["changes"] == {}
    assert server.delete_workspace(w["id"])["deleted"]


def test_probability_only_small_sample():
    d = pd.DataFrame({"y": [0, 1] * 3, "score": [0.1, 0.9] * 3})
    result = run(
        d, Config(target="y", probability="score", positive="1", modules=["Evaluation"])
    )
    assert result["data"]["metrics"]["roc_auc"] == 1
    assert "accuracy" not in result["data"]["metrics"]
    assert result["findings"][0]["status"] == "inconclusive"


def test_invalid_roles_and_limits():
    d = pd.DataFrame({"a": [0, 1], "b": [1, 2]})
    for opts in [
        {"task": "regression", "probability": "a"},
        {"target": "a", "group": "a"},
        {"local_row": 2},
        {"features": ["b", "b"]},
        {"modules": ["Quality", "Quality"]},
        {"probabilities": {"one": ""}},
    ]:
        with pytest.raises(ValueError):
            run(d, Config(**opts))
    with pytest.raises(ValueError):
        Config(rules={"a": {"kind": "numeric", "minimum": 5, "maximum": 1}})
    with pytest.raises(ValueError):
        parse(b"a\n" + b"1\n" * 20001, "csv")
