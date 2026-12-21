import os
import json
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect
import pytest


@pytest.fixture
def page(live):
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH"), args=["--no-sandbox"]
        )
        tab = b.new_page(viewport={"width": 1366, "height": 900})
        tab.set_default_timeout(18000)
        errors = []
        tab.on("pageerror", lambda exc: errors.append(str(exc)))
        yield tab
        b.close()
        assert not errors


def test_web(page, live):
    page.goto(live)
    page.get_by_label("Access token").fill("test" * 12)
    page.get_by_text("Unlock studio").click()
    page.get_by_text("Rows audited").wait_for()
    assert page.get_by_text("2,400", exact=True).is_visible()
    page.get_by_label("Chart feature").select_option("age")
    page.get_by_placeholder("Search checks").fill("schema")
    page.get_by_role("button", name="Schema violations").click()
    expect(page.get_by_role("dialog")).to_contain_text("age")
    page.keyboard.press("Escape")
    for label in [
        "Data quality",
        "Leakage & methodology",
        "Model evaluation",
        "Error analysis",
        "Drift monitoring",
        "Fairness",
        "Explainability",
        "Robustness",
        "Audit reports",
        "Audit settings",
    ]:
        page.locator("nav").get_by_text(label, exact=True).click()
        expect(page.locator("h1")).to_have_text(label)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_label("Open menu").click()
    page.locator("nav").get_by_text("Datasets").click()
    page.get_by_placeholder("My evaluation").fill("Independent data")
    page.locator('[name="current"]').set_input_files(
        {
            "name": "pairs.csv",
            "mimeType": "text/csv",
            "buffer": b"target,prediction\n1,1\n1,0\n0,0\n0,0\n",
        }
    )
    page.get_by_text("Upload & configure").click()
    page.get_by_label("Ground truth").select_option("target")
    page.get_by_label("Predictions").select_option("prediction")
    page.get_by_text("Run configured audit").click()
    page.get_by_text("Rows audited").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_label("Open menu").click()
    page.locator("nav").get_by_text("Audit reports").click()
    with page.expect_download() as download:
        page.get_by_text("JSON", exact=True).click()
    assert (
        json.loads(download.value.path().read_text(encoding="utf-8"))["data"][
            "metrics"
        ]["accuracy"]
        == 0.75
    )


def test_widget_host(page):
    def rpc(name, args):
        response = httpx.post(
            "http://127.0.0.1:8112/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": name, "arguments": args},
            },
            headers={
                "Authorization": "Bearer " + "local" * 9,
                "Accept": "application/json, text/event-stream",
            },
            trust_env=False,
            timeout=50,
        )
        return response.json()["result"]

    page.expose_function("invoke", rpc)
    page.set_content("""<iframe width="440" height="720"></iframe><script>
    window.addEventListener('message',async e=>{
      const {id,method,params}=e.data
      const send=msg=>e.source.postMessage({jsonrpc:"2.0",...msg},"*")
      if(method==="ui/initialize")send({id,result:{protocolVersion:params.protocolVersion,hostInfo:{name:"test",version:"1.0.0"},hostCapabilities:{serverTools:{}},hostContext:{theme:"light"}}})
      if(method==="ui/notifications/initialized")send({method:"ui/notifications/tool-result",params:await invoke("list_workspaces",{})})
      if(method==="tools/call")send({id,result:await invoke(params.name,params.arguments||{})})
    })
    </script>""")
    page.locator("iframe").evaluate(
        "(el,src)=>el.srcdoc=src",
        Path("apps/chatgpt/dist/widget.html").read_text(encoding="utf-8"),
    )
    f = page.frame_locator("iframe")
    f.locator("#demo").select_option("credit")
    f.get_by_text("Create demo").click()
    f.get_by_text("Run audit").click()
    f.get_by_text("Missing values", exact=False).first.click()
    expect(f.locator("#evidence")).to_contain_text("utilization", timeout=10000)


def test_residual_view(page, live):
    page.goto(live)
    page.get_by_label("Access token").fill("test" * 12)
    page.get_by_text("Unlock studio").click()
    page.get_by_text("Rows audited").wait_for()
    page.locator("nav").get_by_text("Datasets").click()
    page.get_by_text("Delivery cost", exact=True).locator("../..").get_by_role(
        "button", name="Open"
    ).click()
    page.get_by_text("Rows audited").wait_for()
    page.locator("nav").get_by_text("Error analysis").click()
    expect(page.get_by_text("Residual distribution", exact=False)).to_be_visible()
    expect(page.get_by_role("columnheader", name="Interval")).to_be_visible()
