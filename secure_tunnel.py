"""Run ML Audit Studio in synthetic-only mode with an outbound Secure MCP Tunnel."""

import argparse
import getpass
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from zipfile import ZipFile
import warnings

ROOT = Path(__file__).resolve().parent
BIN = ROOT / ".private" / "bin"
MCP = "http://127.0.0.1:8112/mcp"
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


TUNNEL_CLIENT_VERSION = "v0.0.23"
CHECKSUMS = {
    "tunnel-client-v0.0.23-darwin-amd64.zip": "26de56db159b428c583e29ddeaf5fdce29847c42bf9cd3b2e05c33ff9fdf11ee",
    "tunnel-client-v0.0.23-darwin-arm64.zip": "945de1baef2786169f61ea487e6ba5d97ceaa675fa4d4be6f96908eba70232e7",
    "tunnel-client-v0.0.23-linux-amd64.zip": "efec9415c4a565f569d93cb535782428bf53d0ec9566afbb80a352e8525c192f",
    "tunnel-client-v0.0.23-linux-arm64.zip": "eb2613d8d6dbcfdb6ed1babf9e7cedb031a4294e9ebddeead74b59621a06787a",
    "tunnel-client-v0.0.23-windows-amd64.zip": "9a6916c05318ec1eca4caeb2b1706e6f888560476633784aa93b887519bc5e36",
    "tunnel-client-v0.0.23-windows-arm64.zip": "29e8c117560d0ec4b81c0ae4ce99d9469a4070a6c842ce18af8f46a0c7270ba1",
}


def release():
    arch = {"amd64": "amd64", "x86_64": "amd64", "arm64": "arm64", "aarch64": "arm64"}[
        platform.machine().lower()
    ]
    system = platform.system().lower()
    name = "tunnel-client" + (".exe" if system == "windows" else "")
    BIN.mkdir(mode=0o700, parents=True, exist_ok=True)
    tag = TUNNEL_CLIENT_VERSION
    asset = f"tunnel-client-{tag}-{system}-{arch}.zip"
    if asset not in CHECKSUMS:
        raise SystemExit("Unpinned tunnel platform")
    archive = BIN / asset
    if not archive.exists():
        with (
            urllib.request.urlopen(
                f"https://github.com/openai/tunnel-client/releases/download/{tag}/{asset}",
                timeout=90,
            ) as remote,
            archive.open("wb") as target,
        ):
            shutil.copyfileobj(remote, target)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != CHECKSUMS[asset]:
        archive.unlink()
        raise SystemExit("Tunnel client checksum mismatch. Download aborted.")
    binary = BIN / name
    with ZipFile(archive) as z:
        binary.write_bytes(z.read(name))
    binary.chmod(0o700)
    return str(binary)


def ensure_free():
    for port in (8111, 8112):
        with socket.socket() as s:
            # Match the servers: a just-closed loopback listener leaves TIME_WAIT
            # sockets, and Linux refuses a plain bind until those expire.
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
            except OSError as exc:
                raise SystemExit(f"Port {port} is already in use") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preflight",
        action="store_true",
        help="Check local MCP discovery and widget only",
    )
    parser.add_argument("--tunnel-id", default=os.getenv("CONTROL_PLANE_TUNNEL_ID", ""))
    args = parser.parse_args()
    os.chdir(ROOT)
    ensure_free()
    key = os.environ.pop("CONTROL_PLANE_API_KEY", "")
    os.environ.pop("OPENAI_ADMIN_KEY", None)
    if not (ROOT / "apps/chatgpt/dist/widget.html").exists():
        npm = shutil.which("npm")
        if not npm:
            raise SystemExit("Node.js with npm is required to build the widget.")
        for command in (["ci"], ["run", "build"]):
            subprocess.run([npm, *command], cwd=ROOT / "apps/chatgpt", check=True)
    children = []
    with tempfile.TemporaryDirectory() as temp:
        env = dict(
            os.environ,
            DEMO_ONLY="1",
            MCP_BIND="127.0.0.1",
            MCP_PUBLIC_HOST="localhost",
            MCP_FILE_HOSTS="",
            MCP_TOKENS="",
            STUDIO_ACCESS_TOKEN="",
            PROTECTED_STORAGE="0",
            AUDIT_DB=str(Path(temp) / "synthetic.sqlite"),
            AUDIT_API="http://127.0.0.1:8111",
            PYTHONPATH=str(ROOT / "packages"),
        )
        try:
            for command in (
                [
                    "uvicorn",
                    "apps.api.main:app",
                    "--no-proxy-headers",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8111",
                ],
                ["apps.chatgpt.server"],
            ):
                children.append(
                    subprocess.Popen([sys.executable, "-m", *command], env=env)
                )

            def check():
                if any(p.poll() is not None for p in children):
                    raise SystemExit("A service stopped. See messages above.")

            for _ in range(90):
                check()
                try:
                    LOCAL.open("http://127.0.0.1:8111/api/health", timeout=2).close()
                    request = urllib.request.Request(
                        MCP,
                        data=json.dumps(
                            {
                                "jsonrpc": "2.0",
                                "method": "tools/list",
                                "params": {},
                                "id": 1,
                            }
                        ).encode(),
                        headers={
                            "Content-Type": "application/json",
                            "Accept": "application/json, text/event-stream",
                        },
                    )
                    with LOCAL.open(request, timeout=3) as response:
                        tools = json.load(response)["result"]["tools"]
                    if not {"list_workspaces", "run_audit", "report_summary"} <= {
                        t["name"] for t in tools
                    }:
                        raise SystemExit("Audit tools unavailable")
                    render = next(t for t in tools if t["name"] == "list_workspaces")
                    uri = render["_meta"]["ui"]["resourceUri"]
                    widget_request = urllib.request.Request(
                        MCP,
                        data=json.dumps(
                            {
                                "jsonrpc": "2.0",
                                "method": "resources/read",
                                "params": {"uri": uri},
                                "id": 2,
                            }
                        ).encode(),
                        headers={
                            "Content-Type": "application/json",
                            "Accept": "application/json, text/event-stream",
                        },
                    )
                    with LOCAL.open(widget_request, timeout=5) as response:
                        html = json.load(response)["result"]["contents"][0]["text"]
                    if "ML Audit Studio" not in html or "/*bundle*/" in html:
                        raise SystemExit("Missing bundled widget")
                    break
                except OSError:
                    time.sleep(0.4)
            else:
                raise SystemExit("Could not reach ML Audit Studio")
            print(
                f"Local MCP discovery passed for {len(tools)} tools. Synthetic datasets only."
            )
            if args.preflight:
                return
            tunnel_id = args.tunnel_id or input("OpenAI tunnel ID: ").strip()
            if not re.fullmatch("tunnel_[a-zA-Z0-9_-]+", tunnel_id):
                raise SystemExit("Invalid tunnel ID")
            client = release()
            if not key:
                if not sys.stdin.isatty():
                    raise SystemExit("A private terminal is required.")
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    key = getpass.getpass(
                        "OpenAI tunnel runtime key (hidden): "
                    ).strip()
            if not key:
                raise SystemExit("Missing tunnel runtime key")
            health_file = Path(temp) / "health-url"
            tunnel_env = {
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in {
                    "PATH",
                    "HOME",
                    "USERPROFILE",
                    "TEMP",
                    "TMP",
                    "SYSTEMROOT",
                    "HTTPS_PROXY",
                    "NO_PROXY",
                }
            }
            tunnel_env["CONTROL_PLANE_API_KEY"] = key
            flags = [
                "--control-plane.tunnel-id",
                tunnel_id,
                "--control-plane.api-key",
                "env:CONTROL_PLANE_API_KEY",
                "--mcp.server-url",
                MCP,
                "--health.listen-addr",
                "127.0.0.1:0",
                "--health.url-file",
                str(health_file),
            ]
            subprocess.run([client, "doctor", *flags], env=tunnel_env, check=True)
            children.append(subprocess.Popen([client, "run", *flags], env=tunnel_env))
            del tunnel_env["CONTROL_PLANE_API_KEY"], key
            for _ in range(120):
                check()
                if health_file.exists():
                    url = health_file.read_text().strip().rstrip("/")
                    if re.fullmatch(r"http://127\.0\.0\.1:\d+", url):
                        try:
                            if LOCAL.open(url + "/readyz", timeout=2).status == 200:
                                break
                        except OSError:
                            pass
                time.sleep(1)
            else:
                raise SystemExit("Tunnel did not become ready.")
            print(
                "Tunnel ready. Leave this terminal running during installation and use. Ctrl+C stops the tunnel."
            )
            while True:
                check()
                time.sleep(2)
        except KeyboardInterrupt:
            pass
        finally:
            for child in reversed(children):
                if child.poll() is None:
                    child.terminate()
                try:
                    child.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


if __name__ == "__main__":
    main()
