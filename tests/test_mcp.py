import asyncio
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


def test_wire(live):
    asyncio.run(wire())


async def wire():
    async with (
        httpx.AsyncClient(
            headers={"Authorization": "Bearer " + "local" * 9},
            trust_env=False,
            timeout=60,
        ) as http,
        streamable_http_client("http://127.0.0.1:8112/mcp", http_client=http) as (
            receive,
            send,
            _,
        ),
        ClientSession(receive, send) as client,
    ):
        await client.initialize()
        tools = {v.name: v for v in (await client.list_tools()).tools}
        assert len(tools) == 9
        uri = tools["list_workspaces"].meta["ui"]["resourceUri"]
        assert tools["import_dataset"].meta["openai/fileParams"] == [
            "file",
            "train",
            "reference",
        ]
        resource = (await client.read_resource(uri)).contents[0]
        assert (
            "profile=mcp-app" in resource.mimeType
            and "ML Audit Studio" in resource.text
        )

        async def invoke(name, **kwargs):
            r = await client.call_tool(name, kwargs)
            assert not r.isError, r.content
            return r.structuredContent

        assert "binary" in (await invoke("list_workspaces"))["demos"]
        w = (await invoke("create_audit", demo="leak"))["id"]
        assert (await invoke("select_dataset", workspace_id=w))["info"]["train"]
        a = await invoke("run_audit", workspace_id=w)
        assert a["metrics"]["accuracy"] > 0
        b = await invoke(
            "run_audit", workspace_id=w, configuration={"modules": ["Quality"]}
        )
        assert (await invoke("report_summary", workspace_id=w, run_id=b["run_id"]))[
            "status"
        ] == "complete"
        assert (
            await invoke(
                "inspect_finding",
                workspace_id=w,
                run_id=a["run_id"],
                check_id="L.signal.post_decision",
            )
        )["status"] == "issue detected"
        assert (
            await invoke(
                "compare_runs", workspace_id=w, first=a["run_id"], second=b["run_id"]
            )
        )["changes"]
        assert (await invoke("delete_workspace", workspace_id=w))["deleted"]
