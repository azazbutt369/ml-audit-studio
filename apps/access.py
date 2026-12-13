"""Single-process deployment controls shared by API and MCP."""

import os
import time
import threading
import secrets
import re
from starlette.responses import JSONResponse

DEMO = os.getenv("DEMO_ONLY", "1")
if DEMO not in {"0", "1"}:
    raise RuntimeError("Set DEMO_ONLY to 0 or 1")
DEMO = DEMO == "1"


def valid_secret(token):
    return bool(re.fullmatch(r"[a-zA-Z0-9_-]{32,128}", token))


def authenticated(header, tokens):
    candidate = header.removeprefix("Bearer ")
    if not header.startswith("Bearer ") or not valid_secret(candidate):
        return None
    return next(
        (
            key
            for key in tokens
            if valid_secret(key) and secrets.compare_digest(key, candidate)
        ),
        None,
    )


class Limit:
    """Fixed-minute per-peer and service ceilings with bounded state."""

    def __init__(self, peer=180, total=1800):
        self.peer, self.total = peer, total
        self.lock = threading.Lock()
        self.window = -1

    def allow(self, host):
        with self.lock:
            window = int(time.monotonic() // 60)
            if self.window != window:
                self.window = window
                self.clients = {}
                self.count = 0
            if self.count >= self.total or self.clients.get(host, 0) >= self.peer:
                return False
            self.clients[host] = self.clients.get(host, 0) + 1
            self.count += 1
            return True


def reject(status, message):
    return JSONResponse(
        {"detail": message},
        status,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
