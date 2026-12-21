import io
import time
import zipfile
import pandas as pd
from pypdf import PdfReader
import pytest
from fastapi.testclient import TestClient
from apps.api.main import app
from apps.api.ingest import parse
from apps.chatgpt.server import download
from apps.api.worker import execute
import base64

h = {"Authorization": "Bearer " + "test" * 12, "X-Workspace-Key": "a" * 50}
api = TestClient(app, headers=h)
url = "/api/workspaces"


@pytest.mark.parametrize("ext", ["csv", "xlsx", "parquet"])
def test_ingest(ext):
    d = pd.DataFrame({"x": [1, 2], "name": ["bob", "alice"]})
    b = io.BytesIO()
    if ext == "xlsx":
        d.to_excel(b, index=False)
    elif ext == "csv":
        d.to_csv(b, index=False)
    else:
        d.to_parquet(b, index=False)
    pd.testing.assert_frame_equal(parse(b.getvalue(), ext), d)
    data = api.post(url, files={"current": ("current." + ext, b.getvalue())})
    assert data.status_code == 200, data.text
    assert data.json()["info"]["current"]["columns"] == ["x", "name"]


def test_jobs_reports_isolation():
    assert TestClient(app).get(url).status_code == 401
    body = api.post(
        url,
        files={"current": ("example.csv", b"truth,predicted\n1,1\n0,1\n0,0\n1,1\n")},
    ).json()
    w = url + "/" + body["id"]
    assert api.post(w + "/runs", json={"target": "unknown"}).status_code == 422
    assert api.post(w + "/runs", json={"alpha": 100}).status_code == 422
    assert api.post(w + "/runs", json={"task": "unknown"}).status_code == 422
    job = api.post(w + "/runs", json={"target": "truth", "prediction": "predicted"})
    assert job.status_code == 202
    r = w + "/runs/" + job.json()["id"]
    for _ in range(200):
        report = api.get(r).json()
        if report["status"] != "running":
            break
        time.sleep(0.1)
    assert report["status"] == "complete"
    assert report["data"]["metrics"]["accuracy"] == 0.75
    exported = api.get(r + "?format=json").json()
    assert "errors" not in exported["data"] and exported["examples_redacted"]
    assert api.get(r + "?format=json&redact_examples=false").json()["data"]["errors"]
    assert exported["findings"] == report["findings"]
    pdf = PdfReader(io.BytesIO(api.get(r + "?format=pdf").content))
    content = "".join(p.extract_text() for p in pdf.pages)
    assert "0.75" in content and all(f["id"] in content for f in exported["findings"])
    stranger = TestClient(
        app,
        headers={"Authorization": "Bearer " + "test" * 12, "X-Workspace-Key": "b" * 50},
    )
    assert stranger.get(r).status_code == stranger.delete(w).status_code == 404
    assert api.delete(w).status_code == 200
    assert api.get(r).status_code == 404


@pytest.mark.parametrize(
    "name,payload",
    [
        ("bad.csv", b"a,a\n1,2"),
        ("bad.csv", b"a,b\n1"),
        ("bad.csv", b"field\n" + b"x" * 257),
        ("bad.parquet", b"PAR1bad"),
        ("bad.xlsx", b"bad"),
        ("artifact.joblib", b"test"),
        ("bad.csv", b"a\n\x00"),
    ],
)
def test_malformed(name, payload):
    with pytest.raises((ValueError, zipfile.BadZipFile)):
        parse(payload, name.split(".")[-1])


def test_upload_controls():
    for name, data, status in [
        ("../exploit.csv", b"a\n1", 422),
        ("x.pkl", b"xx", 422),
        ("x.csv", b"a" * 4194305, 413),
    ]:
        response = api.post(url, files={"current": (name, data)})
        assert response.status_code == status
        assert "Traceback" not in response.text
    assert (
        api.post(
            url, data={"demo": "credit"}, files={"current": ("x.csv", b"a\n1")}
        ).status_code
        == 422
    )
    for name in ["../x", "vbaProject.bin", "xl/worksheet.xml"]:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(name, b"0" * 500000)
        with pytest.raises(ValueError):
            parse(buf.getvalue(), "xlsx")
    for host in ["http://127.0.0.1", "file:///etc/passwd", "https://untrusted.test/x"]:
        with pytest.raises(ValueError):
            download({"file_id": "id", "download_url": host})


def test_worker():
    files = {"current": ["csv", base64.b64encode(b"a\n1\n2").decode()]}
    assert execute({"files": files})["current"]["rows"] == 2
    assert execute({"files": files, "config": {}})["inputs"]["current"]["rows"] == 2
