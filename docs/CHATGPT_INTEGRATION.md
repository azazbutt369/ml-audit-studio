# ChatGPT, MCP and local validation

The Python MCP SDK serves stateless Streamable HTTP at [the local endpoint](http://127.0.0.1:8112/mcp). The widget bundles @modelcontextprotocol/ext-apps. Its resource is ui://widget/ml-audit-v2.html with MIME text/html;profile=mcp-app. Only list_workspaces advertises rendering. The host handles server tool calls. The widget CSP requests no external origins. Rebuild after edits and version cached resources when deploying changed markup.

## Synthetic-only connection

1. Build with Python 3.12, Node 24 and `python studio.py build`. Start `python studio.py web` and `python studio.py mcp` in separate activated shells with DEMO_ONLY=1. Alternatively, stop both and run `python secure_tunnel.py --preflight` to start temporary services and check tool and widget discovery without account credentials.
2. In an MCP client call list_workspaces. Choose Credit risk, inspect the configuration and open the fixed audit. Verify that the report is synthetic, has 2,400 evaluation rows and contains Q.missing. The public profile runs the analytical engine at startup. Opening an audit reuses its immutable result. The same report ID should be returned on repeated reads until restart.
3. For a permitted ChatGPT host test use [START-HERE](../START-HERE.md) and an approved synthetic-only tunnel. Verify the selected workspace, developer connection, tool discovery and widget rendering. Run the same query from ChatGPT and compare report hashes against the host. Do not enable private ingestion or send credentials through chat. A tunnel preflight cannot verify installation or publication.

| Tool | Public synthetic profile | Private profile |
|---|---|---|
| list_workspaces | Open picker and fixed examples | List authorized connector workspaces |
| select_dataset | Inspect roles, fixed configuration and report | Inspect owned roles, configuration and history |
| create_audit | Select a shared example | Create a separate example |
| run_audit | Return precomputed summary with fixed configuration | Queue a new audit with validated overrides |
| report_summary | Read metrics and checks | Poll status and read metrics and checks |
| inspect_finding | Read measured evidence | Read a finding for an owned run |
| compare_runs | Only one fixed report per workspace | Compare two runs within one workspace |
| import_dataset | Absent | Import authorized attachments if enabled |
| delete_workspace | Absent | Delete after confirmation |

## Private MCP

The private HTTP wrapper requires a separate bearer token per caller from MCP_TOKENS. Use only the supplied ASGI application entry point. The server derives independent workspace capabilities and authenticates to the API. Browser sessions have separate capabilities. See [deployment](DEPLOYMENT.md) for credential handling. This is a private client transport, with no OAuth authorization server. Connecting a real multi-user ChatGPT host to private data remains outside the verified profile.

After about 12.6 seconds plus network time a job may still be running. Retain workspace_id and run_id and call report_summary after poll_after_seconds. The widget polls every two seconds up to 80 times, after which View can retrieve status. A worker timeout is 50 seconds after it starts. Queue time is additional. Inspect only completed results.

Private import expects host file objects for file, train and reference with file_id and download_url and optional file_name or mime_type. Default MCP_FILE_HOSTS is empty. Allow only exact verified HTTPS hosts and separately restrict egress. DNS answers must all be public unicast. Connections use the numeric address, original Host and TLS SNI, certificate checks, no proxies or redirects and a 4 MiB cap per attachment. Signed delivery is unverified. Use the separate private web upload if attachment handling is unavailable. Never supply arbitrary local paths.

## Verification and references

tests/test_mcp.py negotiates the real protocol. tests/test_browser.py drives the widget using a browser host bridge. tests/test_demo_wire.py checks synthetic-only HTTP tools and the browser. tests/test_security.py checks bearer isolation. File delivery tests mock DNS and HTTPS bodies. Live ChatGPT, signed file delivery, OAuth and store publication are separate operational gates.

- [Apps SDK UI](https://developers.openai.com/apps-sdk/build/chatgpt-ui/)
- [Apps SDK reference](https://developers.openai.com/apps-sdk/reference/)
- [MCP server](https://developers.openai.com/apps-sdk/build/mcp-server/)
- [Connection guide](https://developers.openai.com/apps-sdk/deploy/connect-chatgpt/)
- [Tunnel client v0.0.23 release](https://github.com/openai/tunnel-client/releases/tag/v0.0.23)

The launcher embeds SHA-256 values for the six individually named OS and architecture ZIPs in this release. The Linux x86-64 archive was also hashed locally. Review trusted release metadata and provenance before changing pins. Matching a pinned hash detects changes after selection and does not independently attest upstream builds.
