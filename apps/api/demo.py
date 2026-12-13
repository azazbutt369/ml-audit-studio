"""Build exactly one immutable synthetic report per catalog entry at startup."""

from hashlib import sha256
import time
from audit_core import Config
from .worker import execute


def materialize(samples, catalog, encode):
    spaces = []
    results = {}
    for demo, item in catalog.items():
        files = {
            role: encode("csv", (samples / name).read_bytes())
            for role, name in item["files"].items()
        }
        config = Config(**item["config"]).model_dump()
        info = execute(dict(files=files))
        report = execute(dict(files=files, config=config))
        w = sha256(demo.encode()).hexdigest()[:32]
        r = sha256((demo + report["timestamp"]).encode()).hexdigest()[:32]
        report.update(id=r, demo=demo, workspace=item["name"])
        results[(w, r)] = report
        spaces.append(
            dict(
                id=w,
                demo=demo,
                name=item["name"],
                config=config,
                info=info,
                runs=[dict(id=r, status="complete", created=time.time())],
            )
        )
    return spaces, results
