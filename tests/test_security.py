from concurrent.futures import ThreadPoolExecutor
import io
import os
import subprocess
import sys
import time
import zipfile
import httpx
import pytest
from fastapi.testclient import TestClient
from apps.api import main
from apps.api.ingest import bounded_workbook
from apps.chatgpt import server
from apps.access import Limit
import secure_tunnel


def test_access_headers_rate():
    client = TestClient(main.app, headers={"X-Workspace-Key": "x" * 64})
    assert client.get("/api/workspaces").status_code == 401
    headers = client.get("/api/health").headers
    for rule in ["frame-ancestors 'none'", "form-action 'self'"]:
        assert rule in headers["content-security-policy"]
    lim = Limit(1, 2)
    assert lim.allow("a") and not lim.allow("a")
    assert lim.allow("b") and not lim.allow("c")


def test_storage_gate(tmp_path):
    env = dict(
        os.environ,
        AUDIT_DB=str(tmp_path / "protected.sqlite"),
        PYTHONPATH="packages",
        PROTECTED_STORAGE="0",
    )
    proc = subprocess.run(
        [sys.executable, "-c", "import apps.api.main"], env=env, capture_output=True
    )
    assert proc.returncode and b"PROTECTED_STORAGE" in proc.stderr
    assert not (tmp_path / "protected.sqlite").exists()


def test_wal_retention():
    def insert(i):
        with main.database() as db:
            assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
            db.execute(
                "INSERT INTO workspaces VALUES(?,?,?,?,?,?,?,?)",
                (str(i), "expired", "a", "", "{}", "{}", "{}", 0),
            )

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(insert, range(32)))
    main.cleanup()
    with main.database() as db:
        assert not db.execute(
            "SELECT 1 FROM workspaces WHERE owner='expired'"
        ).fetchall()


def test_archive_counter():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/data.xml", bytes(range(100)) * 100)
    with pytest.raises(ValueError):
        bounded_workbook(b, limit=500)
    raw = bytearray(b.getvalue())
    pos = raw.index(b"PK\x01\x02") + 24
    raw[pos : pos + 4] = (300).to_bytes(4, "little")
    with pytest.raises((ValueError, zipfile.BadZipFile)):
        bounded_workbook(io.BytesIO(raw))


def test_output_cap():
    start = time.monotonic()
    with pytest.raises(ValueError):
        main.bounded_process(
            [
                sys.executable,
                "-c",
                "import sys,time;sys.stdout.buffer.write(b'x'*11000000);time.sleep(30)",
            ],
            b"",
            timeout=15,
        )
    assert time.monotonic() - start < 10


@pytest.mark.parametrize(
    "ip", ["127.0.0.1", "169.254.169.254", "::1", "10.0.0.1", "::ffff:127.0.0.1"]
)
def test_dns(monkeypatch, ip):
    monkeypatch.setenv("MCP_FILE_HOSTS", "files.example.org")
    monkeypatch.setattr(
        server.socket,
        "getaddrinfo",
        lambda *a, **k: [(None, None, None, None, (v, 443)) for v in ["8.8.8.8", ip]],
    )
    with pytest.raises(ValueError, match="Unsafe attachment"):
        server.download(
            dict(
                file_id="1",
                file_name="test.csv",
                download_url="https://files.example.org/in",
            )
        )


def test_pinned_tunnel(monkeypatch, tmp_path):
    monkeypatch.setattr(secure_tunnel, "BIN", tmp_path)
    monkeypatch.setattr(secure_tunnel.platform, "machine", lambda: "AMD64")
    monkeypatch.setattr(secure_tunnel.platform, "system", lambda: "Windows")
    (tmp_path / "tunnel-client-v0.0.23-windows-amd64.zip").write_bytes(b"invalid")
    with pytest.raises(SystemExit, match="checksum"):
        secure_tunnel.release()
    monkeypatch.setattr(secure_tunnel, "TUNNEL_CLIENT_VERSION", "latest")
    with pytest.raises(SystemExit, match="Unpinned"):
        secure_tunnel.release()


def test_pending(monkeypatch):
    monkeypatch.setattr(server.time, "sleep", lambda x: None)
    monkeypatch.setattr(server, "select_dataset", lambda w: {"config": {}})
    monkeypatch.setattr(
        server, "call", lambda *a, **k: {"status": "running", "id": "b" * 32}
    )
    r = server.run_audit("a" * 32)
    assert r["run_id"] == "b" * 32 and r["next_tool"] == "report_summary"


def test_private_wire_isolation(live):
    with httpx.Client(trust_env=False, timeout=30) as client:

        def request(token, method, args):
            return client.post(
                "http://127.0.0.1:8112/mcp",
                headers={
                    "Authorization": "Bearer " + token,
                    "Accept": "application/json, text/event-stream",
                },
                json={
                    "jsonrpc": "2.0",
                    "id": 22,
                    "method": "tools/call",
                    "params": {"name": method, "arguments": args},
                },
            )

        assert request("bad", "list_workspaces", {}).status_code == 401
        one, two = "local" * 9, "other" * 9
        w = request(one, "create_audit", {"demo": "groups"}).json()["result"][
            "structuredContent"
        ]["id"]
        assert w in request(one, "list_workspaces", {}).text
        assert w not in request(two, "list_workspaces", {}).text
        assert request(two, "delete_workspace", {"workspace_id": w}).json()["result"][
            "isError"
        ]
        assert request(one, "delete_workspace", {"workspace_id": w}).json()["result"][
            "structuredContent"
        ]["deleted"]


def test_public_profile(tmp_path):
    db = tmp_path / "untouched.sqlite"
    env = dict(os.environ, DEMO_ONLY="1", AUDIT_DB=str(db), PYTHONPATH="packages")
    child = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "apps.api.main:app",
            "--port",
            "8125",
            "--no-access-log",
        ],
        env=env,
    )
    try:
        with httpx.Client(
            base_url="http://127.0.0.1:8125", trust_env=False, timeout=10
        ) as client:
            for _ in range(180):
                if child.poll() is not None:
                    pytest.fail("demo stopped")
                try:
                    if client.get("/api/health").is_success:
                        break
                except httpx.HTTPError:
                    time.sleep(0.25)
            url = "/api/workspaces"
            spaces = client.get(url).json()["workspaces"]
            assert len(spaces) == 7
            for i in range(64):
                assert (
                    client.get(
                        url, headers={"X-Workspace-Key": str(i).zfill(40)}
                    ).json()["workspaces"]
                    == spaces
                )
            assert (
                client.post(
                    url, files={"current": ("example.csv", b"a\n1")}
                ).status_code
                == 403
            )
            w = spaces[0]
            path = url + "/" + w["id"]
            assert (
                client.delete(path).status_code
                == client.post(path + "/runs", json={}).status_code
                == 403
            )
            assert (
                client.get(path + "/runs/" + w["runs"][0]["id"]).json()["demo"]
                == w["demo"]
            )
            pdf = client.get(path + "/runs/" + w["runs"][0]["id"] + "?format=pdf")
            assert pdf.content.startswith(b"%PDF")
            # The API allows 180 requests per peer per minute. Earlier calls in
            # this test count toward that ceiling, and a slow runner can cross
            # the minute boundary, so keep requesting past a fresh window.
            statuses = []
            for _ in range(220):
                statuses.append(client.get(url).status_code)
                if statuses[-1] == 429:
                    break
            assert 429 in statuses
            assert not db.exists()
    finally:
        child.terminate()
        child.wait(timeout=15)


def test_parquet_resource_boundary():
    import numpy as np
    import pandas as pd
    from apps.api.worker import execute

    df = pd.DataFrame(
        np.tile(np.arange(20000, dtype=np.int32)[:, None], (1, 60)),
        columns=[f"f{i}" for i in range(60)],
    )
    raw = df.to_parquet(index=False, compression="zstd", use_dictionary=False)
    assert len(raw) < 4194304
    payload = dict(
        files={"current": main.encode("parquet", raw)}, config={"modules": ["Quality"]}
    )
    r = main.process(payload)
    print("Parquet 20000x60", len(raw), r["resources"])
    assert r["inputs"]["current"]["columns"] == 60
    assert r["inputs"]["current"]["rows"] == 20000
    assert r["findings"] == execute(payload)["findings"]
