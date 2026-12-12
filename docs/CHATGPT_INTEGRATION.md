# ChatGPT integration

The official [OpenAI Apps SDK UI guide](https://developers.openai.com/apps-sdk/build/chatgpt-ui/), [tool reference](https://developers.openai.com/apps-sdk/reference/) and [MCP server guide](https://developers.openai.com/apps-sdk/build/mcp-server/) informed this connector. The implementation uses the Python MCP SDK and @modelcontextprotocol/ext-apps for the browser bridge. No OpenAI API key or generated analytical estimates are involved.

## Local protocol test

1. Follow the README build and installation steps. Start the web server, then run `python studio.py mcp` in a second environment.
2. Connect a Streamable HTTP MCP client to http://127.0.0.1:8112/mcp. The endpoint supports stateless JSON responses. A plain browser visit does not exercise the protocol.
3. Call list_workspaces to render the widget. Select Credit risk, create a demo, inspect its fields and press Run audit. Open a check and review its evidence. Change a threshold in the configuration JSON, run again and compare the two reports.
4. Tests start their own servers. Stop manual servers before running `python -m pytest tests/test_mcp.py tests/test_browser.py`.

| Tool | Purpose |
|---|---|
| list_workspaces | Render picker with examples and private connector workspaces |
| create_audit | Instantiate one of seven synthetic datasets |
| import_dataset | Import authorized file attachments |
| select_dataset | Inspect role schemas, configuration and prior run IDs |
| run_audit | Merge overrides into stored defaults and run the shared engine |
| report_summary | Poll long jobs or retrieve metrics and checks |
| inspect_finding | Fetch one full evidence record |
| compare_runs | Compare statuses, settings and metrics within a workspace |
| delete_workspace | Remove a workspace and its reports |

Only the render tool links to ui://widget/ml-audit-v1.html. The resource uses text/html;profile=mcp-app. The bundled app receives tool results and calls server tools through the host. Its CSP declares no additional origins. Rebuild after widget changes. Change the template version when deploying a new cached UI.

## Attachments

The host supplies top-level file, train and reference objects via openai/fileParams. Each requires file_id and download_url. Optional file_name and mime_type select the parser. The connector streams up to 4 MiB per file over HTTPS without redirects, forwarding bytes through the same upload validator. It never accepts a local path. Default MCP_FILE_HOSTS is empty and downloads are disabled until the operator sets exact verified hostnames for their deployment. Avoid wildcards. Apply independent outbound network controls and short-lived authorization. If download URLs use redirects, unsupported hosts or lack type information, use a supported attachment or the web app separately. Browser uploads remain private to that browser session.

## Connecting an actual host

For a private development test, use a reachable HTTPS endpoint that forwards /mcp and preserves the approved host. Set MCP_PUBLIC_HOST to that hostname. Use an authenticated gateway for private data and isolate each principal behind its own instance. Until that is in place, use disposable synthetic data with DEMO_ONLY=1, no file hosts and no existing private workspaces. Connect from a ChatGPT workspace with developer access according to the [current connection guide](https://developers.openai.com/apps-sdk/deploy/connect-chatgpt/). Confirm tool discovery, rendering, approvals and download domain behavior on the intended account.

The server process has one private capability shared by clients reaching that process. No per-user OAuth implementation is included. Never expose this instance to unrelated principals. The integration tests use real HTTP tools, a browser host harness and mocked file bytes. Registration, external OAuth, live signed links, store approval and publication require separate verification.

