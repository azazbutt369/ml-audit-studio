"""A private, single-principal Apps SDK connector, using the shared FastAPI contracts."""

from pathlib import Path
from typing import Annotated, Literal, Any
import os
import logging
import secrets
import re
import time
import httpx
from pydantic import WithJsonSchema
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from mcp.server.transport_security import TransportSecuritySettings
from audit_core import Config

logging.getLogger("httpx").setLevel(logging.WARNING)
URI = "ui://widget/ml-audit-v1.html"
KEY = os.environ.get("MCP_WORKSPACE_KEY") or secrets.token_urlsafe(40)
ROOT = os.getenv("AUDIT_API", "http://127.0.0.1:8111").rstrip("/") + "/api/workspaces"
HOST = os.getenv("MCP_PUBLIC_HOST", "localhost")
security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["127.0.0.1:*", "localhost:*", "mcp:*", HOST],
    allowed_origins=["http://localhost:*", "http://127.0.0.1:*", "https://" + HOST],
)
mcp = FastMCP(
    "ML Audit Studio",
    host=os.getenv("MCP_BIND", "127.0.0.1"),
    port=8112,
    stateless_http=True,
    json_response=True,
    transport_security=security,
)
read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
file_schema = {
    "type": "object",
    "properties": {
        k: {"type": "string"}
        for k in ["download_url", "file_id", "file_name", "mime_type"]
    },
    "required": ["download_url", "file_id"],
    "additionalProperties": False,
}
Attachment = Annotated[dict[str, str], WithJsonSchema(file_schema)]


def call(path="", method="GET", **kw):
    try:
        response = httpx.request(
            method,
            ROOT + path,
            headers={"X-Workspace-Key": KEY},
            timeout=60,
            trust_env=False,
            **kw,
        )
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        raise ValueError(
            "Audit request failed. Check roles, limits and workspace availability."
        ) from None


def route(workspace_id, run_id=""):
    if not all(
        re.fullmatch("[0-9a-f]{32}", k)
        for k in ([workspace_id, run_id] if run_id else [workspace_id])
    ):
        raise ValueError("Invalid identifier")
    return "/" + workspace_id + "/runs" + ("/" + run_id if run_id else "")


@mcp.resource(
    URI,
    mime_type="text/html;profile=mcp-app",
    meta={
        "ui": {
            "prefersBorder": True,
            "csp": {"connectDomains": [], "resourceDomains": []},
        }
    },
)
def widget() -> str:
    """Interactive audit controls without direct network access."""
    return (Path(__file__).parent / "dist/widget.html").read_text()


@mcp.tool(
    annotations=read, meta={"ui": {"resourceUri": URI}, "openai/outputTemplate": URI}
)
def list_workspaces() -> dict[str, Any]:
    """Open ML Audit Studio and list synthetic datasets and private connector workspaces."""
    result = call()
    for w in result["workspaces"]:
        w.pop("info")
        w.pop("config")
    return result


@mcp.tool(annotations=read)
def select_dataset(workspace_id: str) -> dict[str, Any]:
    """Return dataset roles, fields, audit defaults and existing run IDs."""
    return next(
        (w for w in call()["workspaces"] if w["id"] == workspace_id),
        {"error": "Unavailable workspace"},
    )


@mcp.tool(annotations=write)
def create_audit(
    demo: Literal[
        "credit", "binary", "multi", "regression", "missing", "leak", "groups"
    ],
) -> dict[str, Any]:
    """Create a separate workspace from a named synthetic example."""
    return call("", "POST", data={"demo": demo})


def download(file):
    from urllib.parse import urlsplit

    url = file.get("download_url", "")
    u = urlsplit(url)
    allowed = {
        h.strip().lower()
        for h in os.getenv("MCP_FILE_HOSTS", "").split(",")
        if h.strip()
    }
    if (
        not file.get("file_id")
        or u.scheme != "https"
        or u.netloc.lower() not in allowed
        or not u.hostname
        or u.username
        or u.password
        or u.port
    ):
        raise ValueError("File import requires a configured HTTPS download host.")
    ext = file.get("file_name", "").split(".")[-1].lower()
    if ext not in {"csv", "parquet", "xlsx"}:
        ext = {
            "text/csv": "csv",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
            "application/vnd.apache.parquet": "parquet",
        }.get(file.get("mime_type"))
    if not ext:
        raise ValueError("Provide a CSV, XLSX or Parquet filename.")
    try:
        with httpx.stream(
            "GET",
            url,
            timeout=10,
            follow_redirects=False,
            trust_env=False,
            headers={"Accept-Encoding": "identity"},
        ) as resp:
            resp.raise_for_status()
            data = bytearray()
            for chunk in resp.iter_raw(65536):
                if len(data) + len(chunk) > 4194304:
                    raise ValueError("File too large")
                data.extend(chunk)
        return ("dataset." + ext, bytes(data))
    except httpx.HTTPError:
        raise ValueError("Download failed or link expired.") from None


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=False, openWorldHint=True
    ),
    meta={"openai/fileParams": ["file", "train", "reference"]},
)
def import_dataset(
    file: Attachment,
    train: Attachment = None,
    reference: Attachment = None,
    name: str = "ChatGPT dataset",
) -> dict[str, Any]:
    """Import authorized evaluation and optional training and reference files into this private server. Requires configured file hosts."""
    files = {
        k: download(v)
        for k, v in [("current", file), ("train", train), ("reference", reference)]
        if v
    }
    return call("", "POST", data={"name": name}, files=files)


def summary(report):
    if report["status"] != "complete":
        return report
    return dict(
        run_id=report["id"],
        status="complete",
        synthetic=bool(report["demo"]),
        timestamp=report["timestamp"],
        inputs=report["inputs"],
        metrics=report["data"].get("metrics", {}),
        checks=[
            {k: f[k] for k in ["id", "module", "title", "status", "n"]}
            for f in report["findings"]
        ],
    )


@mcp.tool(annotations=write)
def run_audit(workspace_id: str, configuration: dict | None = None) -> dict[str, Any]:
    """Run an audit. Override selected defaults using configuration, e.g. modules, features, target, prediction, positive, group, task or thresholds."""
    path = route(workspace_id)
    base = select_dataset(workspace_id)
    if "config" not in base:
        raise ValueError("Workspace unavailable")
    try:
        cfg = Config.model_validate({**base["config"], **(configuration or {})})
    except ValueError:
        raise ValueError("Invalid configuration") from None
    result = call(path, "POST", json=cfg.model_dump())
    for _ in range(36):
        time.sleep(0.35)
        result = call(route(workspace_id, result["id"]))
        if result["status"] != "running":
            break
    return summary(result)


@mcp.tool(annotations=read)
def report_summary(workspace_id: str, run_id: str) -> dict[str, Any]:
    """Get run status, checks, metrics and input fingerprints."""
    return summary(call(route(workspace_id, run_id)))


@mcp.tool(annotations=read)
def inspect_finding(workspace_id: str, run_id: str, check_id: str) -> dict[str, Any]:
    """Retrieve a measured finding, reference, assumptions, limits and recommended investigation."""
    r = call(route(workspace_id, run_id))
    return next(
        (f for f in r.get("findings", []) if f["id"] == check_id),
        {"error": "Finding unavailable"},
    )


@mcp.tool(annotations=read)
def compare_runs(workspace_id: str, first: str, second: str) -> dict[str, Any]:
    """Compare two completed runs within the same workspace, including changed settings."""
    a, b = [call(route(workspace_id, i)) for i in (first, second)]
    if a["status"] != "complete" or b["status"] != "complete":
        return {"error": "Select completed runs"}

    def by_id(x):
        return {f["id"]: f["status"] for f in x["findings"]}

    x, y = by_id(a), by_id(b)
    return dict(
        changes={
            k: [x.get(k), y.get(k)]
            for k in sorted(x.keys() | y.keys())
            if x.get(k) != y.get(k)
        },
        config_changes={
            k: [v, b["config"][k]]
            for k, v in a["config"].items()
            if v != b["config"][k]
        },
        metrics=[r["data"].get("metrics", {}) for r in (a, b)],
    )


@mcp.tool(
    annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=True, openWorldHint=False
    )
)
def delete_workspace(workspace_id: str) -> dict[str, Any]:
    """Permanently delete a workspace and its reports after explicit confirmation."""
    route(workspace_id)
    return call("/" + workspace_id, "DELETE")


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
