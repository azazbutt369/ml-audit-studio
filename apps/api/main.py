from pathlib import Path
import base64
import tempfile
from apps.access import DEMO, Limit, authenticated, valid_secret, reject
from .demo import materialize
import logging
import os
import hashlib
import json
import re
import sqlite3
import sys
import subprocess
import time
import uuid
import threading
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from fastapi import (
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Depends,
    UploadFile,
    Response,
    Request,
)
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from audit_core import Config
from .report import pdf

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "sample_data"
catalog = json.loads((SAMPLES / "catalog.json").read_text(encoding="utf-8"))
DB = Path(os.getenv("AUDIT_DB", ROOT / ".private/studio.sqlite"))
access_token = os.getenv("STUDIO_ACCESS_TOKEN", "")
traffic = Limit()
if not DEMO:
    if not valid_secret(access_token) or os.getenv("PROTECTED_STORAGE") != "1":
        raise RuntimeError(
            "Private mode requires STUDIO_ACCESS_TOKEN and PROTECTED_STORAGE=1 on a protected volume."
        )
    DB.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    if os.name == "posix" and (
        DB.parent.stat().st_mode & 0o077 or DB.parent.stat().st_uid != os.getuid()
    ):
        raise RuntimeError("Use a dedicated owner-only directory for AUDIT_DB.")
    tempfile.tempdir = str(DB.parent.resolve())
pool = ThreadPoolExecutor(max_workers=2)
slots = threading.BoundedSemaphore(6)
parsers = threading.BoundedSemaphore(2)
app = FastAPI(title="ML Audit Studio", docs_url=None, redoc_url=None, openapi_url=None)
TTL = int(os.getenv("AUDIT_TTL", "86400"))
if not 1 <= TTL <= 604800:
    raise RuntimeError("Retention must be 1 to 604800 seconds")


@contextmanager
def database():
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA secure_delete=ON")
            yield conn
    finally:
        conn.close()


if not DEMO:
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS workspaces(id TEXT PRIMARY KEY, owner TEXT, name TEXT, demo TEXT, files TEXT, info TEXT, config TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, workspace TEXT REFERENCES workspaces ON DELETE CASCADE, status TEXT, report TEXT, created REAL);
        UPDATE runs SET status='failed' WHERE status='running';
        """)
    DB.chmod(0o600)


def cleanup():
    with database() as db:
        db.execute("DELETE FROM workspaces WHERE created<?", (time.time() - TTL,))
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def sweeper():
    while True:
        time.sleep(300)
        try:
            cleanup()
        except sqlite3.Error:
            logging.warning("Storage sweep deferred until next cycle")


if not DEMO:
    cleanup()
    threading.Thread(target=sweeper, daemon=True).start()


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path != "/api/health":
        if not traffic.allow(request.client.host if request.client else "unknown"):
            return reject(429, "Request limit reached. Retry next minute.")
        if DEMO and request.method != "GET":
            return reject(403, "Read-only synthetic demonstration")
        if not DEMO and not authenticated(
            request.headers.get("authorization", ""), [access_token]
        ):
            return reject(401, "Private access token required")
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if (
            not length.isdigit()
            or len(length) > 10
            or int(length)
            > (13 * 1024**2 if request.url.path == "/api/workspaces" else 256 * 1024)
            or "transfer-encoding" in request.headers
        ):
            return JSONResponse(
                {"detail": "Request exceeds limits or lacks content length"}, 413
            )
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; connect-src 'self'",
        }
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "detail": "Invalid input. Check column names, numeric ranges and configuration."
        },
        422,
    )


def owner(x_workspace_key: str = Header("")):
    if DEMO:
        return "synthetic"
    if not re.fullmatch("[a-zA-Z0-9_-]{32,128}", x_workspace_key):
        raise HTTPException(401, "Workspace key required")
    return hashlib.sha256(x_workspace_key.encode()).hexdigest()


def worker_env():
    return {
        **{
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "PATH",
                "HOME",
                "SYSTEMROOT",
                "APPDATA",
                "LOCALAPPDATA",
                "USERPROFILE",
                "WINDIR",
                "PYTHONNOUSERSITE",
                "TEMP",
                "TMP",
                "LANG",
                "LD_LIBRARY_PATH",
                "VIRTUAL_ENV",
            }
        },
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "ARROW_DEFAULT_MEMORY_POOL": "system",
        "PYTHONPATH": str(ROOT / "packages"),
    }


def bounded_process(command, body, maximum=10_000_000, timeout=50):
    # Worker reads its entire request before writing. Timer also covers blocked I/O.
    with subprocess.Popen(
        command,
        cwd=ROOT,
        env=worker_env(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as child:
        timer = threading.Timer(timeout, child.kill)
        timer.start()
        try:
            child.stdin.write(body)
            child.stdin.close()
            output = child.stdout.read(maximum + 1)
            if len(output) > maximum or child.wait():
                raise ValueError("Analysis failed or exceeded output limit")
            return output
        finally:
            timer.cancel()
            if child.poll() is None:
                child.kill()
            child.wait()


def process(payload):
    return json.loads(
        bounded_process(
            [sys.executable, "-m", "apps.api.worker"], json.dumps(payload).encode()
        )
    )


def encode(ext, raw):
    return ext, base64.b64encode(raw).decode()


demo_spaces, demo_reports = materialize(SAMPLES, catalog, encode) if DEMO else ([], {})


# Bound serving cost even if every visitor requests every synthetic PDF.
demo_pdfs = {key: pdf(report) for key, report in demo_reports.items()}


def get_space(db, w, user):
    row = db.execute(
        "SELECT * FROM workspaces WHERE id=? AND owner=? AND created>?",
        (w, user, time.time() - TTL),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Workspace unavailable")
    return row


def describe(db, row):
    runs = [
        dict(r)
        for r in db.execute(
            "SELECT id,status,created FROM runs WHERE workspace=? ORDER BY created DESC",
            (row["id"],),
        )
    ]
    return dict(
        id=row["id"],
        name=row["name"],
        demo=row["demo"],
        info=json.loads(row["info"]),
        config=json.loads(row["config"]),
        runs=runs,
    )


@app.get("/api/health")
def health():
    return {"ready": True, "read_only": DEMO}


@app.get("/api/workspaces")
def spaces(user=Depends(owner)):
    if DEMO:
        return dict(
            read_only=True,
            demos={
                k: dict(name=v["name"], expected=v["expected"])
                for k, v in catalog.items()
            },
            workspaces=demo_spaces,
        )
    with database() as db:
        return dict(
            demos={
                k: dict(name=v["name"], expected=v["expected"])
                for k, v in catalog.items()
            },
            workspaces=[
                describe(db, r)
                for r in db.execute(
                    "SELECT id,name,demo,info,config FROM workspaces WHERE owner=? AND created>? ORDER BY created DESC",
                    (user, time.time() - TTL),
                )
            ],
        )


@app.post("/api/workspaces")
def create(
    name: str = Form("My dataset", min_length=1, max_length=64),
    demo: str = Form(""),
    current: UploadFile | None = File(None),
    train: UploadFile | None = File(None),
    reference: UploadFile | None = File(None),
    user=Depends(owner),
):
    files = {}
    if demo:
        if demo not in catalog or current or train or reference:
            raise HTTPException(422, "Select one example or upload files")
        sample = catalog[demo]
        name = sample["name"]
        config = Config(**sample["config"])
        files = {
            k: encode("csv", (SAMPLES / v).read_bytes())
            for k, v in sample["files"].items()
        }
    else:
        if DEMO:
            raise HTTPException(403, "Uploads disabled")
        if not current or not name.isprintable() or not name.strip():
            raise HTTPException(422, "Provide a name and evaluation dataset")
        config = Config()
        for role, file in [
            ("current", current),
            ("train", train),
            ("reference", reference),
        ]:
            if not file:
                continue
            filename = file.filename or ""
            if "/" in filename or "\\" in filename or ".." in filename:
                raise HTTPException(422, "Invalid filename")
            ext = filename.rsplit(".", 1)[-1].lower()
            raw = file.file.read(4194305)
            if len(raw) > 4194304:
                raise HTTPException(413, "Each file must be at most 4 MiB")
            files[role] = encode(ext, raw)
    if not parsers.acquire(False):
        raise HTTPException(429, "Upload capacity reached")
    try:
        info = process(dict(files=files))
    except Exception:
        raise HTTPException(
            422,
            "Invalid dataset. Use UTF-8 CSV, flat Parquet or formula-free XLSX within the stated limits.",
        ) from None
    finally:
        parsers.release()
    w = uuid.uuid4().hex
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if (
            db.execute(
                "SELECT count(*) FROM workspaces WHERE owner=?", (user,)
            ).fetchone()[0]
            >= 12
            or db.execute("SELECT count(*) FROM workspaces").fetchone()[0] >= 60
        ):
            raise HTTPException(
                429, "Workspace limit reached. Delete unused workspaces."
            )
        db.execute(
            "INSERT INTO workspaces VALUES(?,?,?,?,?,?,?,?)",
            (
                w,
                user,
                name,
                demo,
                json.dumps(files),
                json.dumps(info),
                config.model_dump_json(),
                time.time(),
            ),
        )
        return describe(db, get_space(db, w, user))


@app.delete("/api/workspaces/{w}")
def delete(w: str, user=Depends(owner)):
    with database() as db:
        get_space(db, w, user)
        db.execute("DELETE FROM workspaces WHERE id=? AND owner=?", (w, user))
    return {"deleted": True}


def job(w, r, user, c):
    try:
        with database() as db:
            row = get_space(db, w, user)
        report = process(dict(files=json.loads(row["files"]), config=c.model_dump()))
        report.update(workspace=row["name"], id=r, demo=row["demo"])
        with database() as db:
            db.execute(
                "UPDATE runs SET status='complete',report=? WHERE id=?",
                (json.dumps(report, allow_nan=False), r),
            )
    except Exception:
        with database() as db:
            db.execute("UPDATE runs SET status='failed' WHERE id=?", (r,))


@app.post("/api/workspaces/{w}/runs", status_code=202)
def start(w: str, c: Config, user=Depends(owner)):
    r = uuid.uuid4().hex
    acquired = False
    try:
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            row = get_space(db, w, user)
            info = json.loads(row["info"])["current"]
            try:
                import pandas as pd

                c.validate_data(
                    pd.DataFrame(index=range(info["rows"]), columns=info["columns"])
                )
            except ValueError:
                raise HTTPException(
                    422, "Check repeated roles, feature selection and row index."
                ) from None
            if (
                db.execute(
                    "SELECT count(*) FROM runs WHERE workspace=?", (w,)
                ).fetchone()[0]
                >= 20
            ):
                raise HTTPException(429, "20 runs per workspace")
            if not slots.acquire(False):
                raise HTTPException(429, "Audit queue full")
            acquired = True
            db.execute(
                "INSERT INTO runs VALUES(?,?,?,NULL,?)", (r, w, "running", time.time())
            )
            db.execute(
                "UPDATE workspaces SET config=? WHERE id=?", (c.model_dump_json(), w)
            )
        future = pool.submit(job, w, r, user, c)
    except BaseException:
        if acquired:
            slots.release()
            with database() as db:
                db.execute("UPDATE runs SET status='failed' WHERE id=?", (r,))
        raise
    future.add_done_callback(lambda _: slots.release())
    return {"id": r, "status": "running"}


@app.get("/api/workspaces/{w}/runs/{r}")
def result(
    w: str, r: str, format: str = "", redact_examples: bool = True, user=Depends(owner)
):
    if DEMO:
        report = demo_reports.get((w, r))
        if not report:
            raise HTTPException(404, "Run unavailable")
    else:
        with database() as db:
            get_space(db, w, user)
            row = db.execute(
                "SELECT status,report FROM runs WHERE workspace=? AND id=?", (w, r)
            ).fetchone()
            if not row:
                raise HTTPException(404, "Run unavailable")
            if row["status"] != "complete":
                return {"status": row["status"], "id": r}
            report = json.loads(row["report"])
    if format in ["pdf", "json"]:
        if redact_examples and not report.get("demo"):
            report["data"].pop("errors", None)
            report["examples_redacted"] = True
        return Response(
            (demo_pdfs[(w, r)] if DEMO else pdf(report))
            if format == "pdf"
            else json.dumps(report, allow_nan=False),
            media_type="application/" + format,
            headers={
                "Content-Disposition": f'attachment; filename="audit-{r}.{format}"'
            },
        )
    return dict(status="complete", **report)


if (ROOT / "apps/web/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "apps/web/dist", html=True), name="web")
