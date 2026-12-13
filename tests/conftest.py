import os
import tempfile
from pathlib import Path
import subprocess
import sys
import time
import httpx
import pytest

tmp = tempfile.TemporaryDirectory()
os.environ["AUDIT_DB"] = str(Path(tmp.name) / "test.sqlite")
os.environ["DEMO_ONLY"] = "0"
os.environ["PROTECTED_STORAGE"] = "1"
os.environ["STUDIO_ACCESS_TOKEN"] = "test" * 12
os.environ["MCP_TOKENS"] = "local" * 9 + "," + "other" * 9
os.environ["MCP_FILE_HOSTS"] = ""


@pytest.fixture(scope="session")
def live():
    env = dict(
        os.environ,
        PYTHONPATH="packages",
        AUDIT_DB=str(Path(tmp.name) / "live.sqlite"),
        AUDIT_API="http://127.0.0.1:8111",
        MCP_BIND="127.0.0.1",
    )
    workers = []
    try:
        for command, port in [
            (["uvicorn", "apps.api.main:app", "--port", "8111"], 8111),
            (["apps.chatgpt.server"], 8112),
        ]:
            proc = subprocess.Popen([sys.executable, "-m", *command], env=env)
            workers.append(proc)
            for _ in range(120):
                assert proc.poll() is None, "Server stopped"
                try:
                    httpx.get(
                        f"http://127.0.0.1:{port}/api/health",
                        trust_env=False,
                        timeout=1,
                    )
                    break
                except httpx.HTTPError:
                    time.sleep(0.25)
            else:
                raise TimeoutError("Server not ready")
        yield "http://127.0.0.1:8111"
    finally:
        for p in workers:
            p.terminate()
        for p in workers:
            p.wait(timeout=10)
