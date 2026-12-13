"""Public profile over real loopback HTTP. No account or outbound calls."""

import os
import subprocess
import sys
import time

import httpx
from playwright.sync_api import sync_playwright, expect


def test_public_wire(tmp_path):
    env = dict(
        os.environ,
        DEMO_ONLY="1",
        AUDIT_DB=str(tmp_path / "unused.sqlite"),
        PYTHONPATH="packages",
        AUDIT_API="http://127.0.0.1:8126",
        MCP_BIND="127.0.0.1",
    )
    # Use a separate process and port from the session-scoped private connector.
    children = []
    try:
        for app, port in [
            ("apps.api.main:app", 8126),
            ("apps.chatgpt.server:application", 8127),
        ]:
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    app,
                    "--port",
                    str(port),
                    "--no-access-log",
                ],
                env=env,
            )
            children.append(proc)
            for _ in range(180):
                assert proc.poll() is None
                try:
                    httpx.get(f"http://127.0.0.1:{port}/api/health", trust_env=False)
                    break
                except httpx.HTTPError:
                    time.sleep(0.25)
        with httpx.Client(
            base_url="http://127.0.0.1:8127",
            trust_env=False,
            headers={"Accept": "application/json, text/event-stream"},
        ) as client:

            def rpc(method, params):
                response = client.post(
                    "/mcp", json=dict(jsonrpc="2.0", method=method, id=4, params=params)
                )
                return response.json()["result"]

            tools = {v["name"] for v in rpc("tools/list", {})["tools"]}
            assert (
                len(tools) == 7 and not {"import_dataset", "delete_workspace"} & tools
            )

            def invoke(name, **kw):
                return rpc("tools/call", dict(name=name, arguments=kw))[
                    "structuredContent"
                ]

            space = invoke("create_audit", demo="credit")
            result = invoke("run_audit", workspace_id=space["id"])
            assert result["synthetic"] and result["status"] == "complete"
            assert result["run_id"] == space["runs"][0]["id"]
            finding = invoke(
                "inspect_finding",
                workspace_id=space["id"],
                run_id=result["run_id"],
                check_id="Q.missing",
            )
            assert finding["status"] == "issue detected" and finding["n"] == 2400
            print(
                "Synthetic MCP audit",
                result["inputs"]["current"]["sha256"],
                len(result["checks"]),
                result["metrics"]["accuracy"],
            )
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=os.getenv("CHROMIUM_PATH"), args=["--no-sandbox"]
            )
            page = browser.new_page(viewport={"width": 1330, "height": 860})
            page.goto(env["AUDIT_API"])
            expect(page.get_by_text("Rows audited")).to_be_visible()
            expect(page.get_by_text("Fixed audit")).to_be_disabled()
            page.locator(".recharts-area-curve").first.wait_for(state="visible")
            if os.getenv("STUDIO_CAPTURE"):
                page.screenshot(path=os.environ["STUDIO_CAPTURE"])
            page.get_by_text("Browse examples").click()
            expect(page.locator('input[type="file"]')).to_have_count(0)
            expect(page.get_by_role("button", name="Open", exact=True)).to_have_count(7)
            page.get_by_text("Delivery cost", exact=True).locator("../..").get_by_role(
                "button", name="Open"
            ).click()
            expect(page.get_by_text("Rows audited")).to_be_visible()
            page.get_by_label("Configure audit").click()
            expect(page.get_by_text("Fixed synthetic configuration")).to_be_visible()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            browser.close()
    finally:
        for proc in children:
            proc.terminate()
            proc.wait(timeout=10)
