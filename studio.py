"""Portable entry point. Run from a Python 3.12 environment."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from dotenv import load_dotenv

root = Path(__file__).resolve().parent
os.chdir(root)
load_dotenv(root / ".env")
os.environ["PYTHONPATH"] = str(root / "packages")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("command", choices=["build", "web", "mcp"])
cmd = parser.parse_args().command
if cmd == "build":
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("Install Node.js 24 LTS with npm.")
    for app in ("web", "chatgpt"):
        for args in [["ci"], ["run", "build"]]:
            subprocess.run([npm, *args], cwd=root / "apps" / app, check=True)
else:
    target = "web" if cmd == "web" else "chatgpt"
    if not (root / "apps" / target / "dist").exists():
        raise SystemExit("Run python studio.py build first.")
    args = (
        [
            "uvicorn",
            "apps.api.main:app",
            "--no-proxy-headers",
            "--host",
            "127.0.0.1",
            "--port",
            "8111",
        ]
        if cmd == "web"
        else ["apps.chatgpt.server"]
    )
    raise SystemExit(subprocess.call([sys.executable, "-m", *args]))
