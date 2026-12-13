"""Isolated parser and analysis subprocess. Only JSON and base64 cross the boundary."""

import sys
import json
import base64
import hashlib
import time


def execute(payload):
    start = time.monotonic()
    from .ingest import parse

    frames = {}
    hashes = {}
    for role, (ext, encoded) in payload["files"].items():
        raw = base64.b64decode(encoded, validate=True)
        frames[role] = parse(
            raw,
            ext,
            {
                k
                for k, v in payload.get("config", {}).get("rules", {}).items()
                if v.get("kind") == "text"
            },
        )
        hashes[role] = hashlib.sha256(raw).hexdigest()
    if "config" not in payload:
        return {
            k: dict(rows=len(v), columns=list(v), sha256=hashes[k])
            for k, v in frames.items()
        }
    from audit_core import run, Config

    report = run(**frames, config=Config(**payload["config"]))
    for k, h in hashes.items():
        report["inputs"][k]["file_sha256"] = h
    report["resources"] = {"wall_seconds": round(time.monotonic() - start, 4)}
    if sys.platform.startswith("linux"):
        import resource

        report["resources"]["peak_rss_kib"] = resource.getrusage(
            resource.RUSAGE_SELF
        ).ru_maxrss
    return report


if __name__ == "__main__":
    from .limits import enforce

    enforce()
    print(json.dumps(execute(json.load(sys.stdin)), allow_nan=False))
