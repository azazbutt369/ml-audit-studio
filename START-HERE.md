# ML Audit Studio · private Team tunnel

Windows users can extract the archive, open the ml-audit-studio folder and run Start-ML-Audit.cmd. Use a trusted host with Python 3.12, pip and outbound HTTPS access. Leave ports 8111 and 8112 free. Install Node 24 with npm for the first widget build. From PowerShell in the extracted folder run `.\Start-ML-Audit.cmd` or double-click it in File Explorer.

This launcher targets the ML Audit Studio tunnel selected by CONTROL_PLANE_TUNNEL_ID or the interactive prompt. It starts a temporary read-only synthetic service, installs locked Python dependencies in a local virtual environment and verifies that the MCP server returns the tools and bundled widget. It fetches the official OpenAI tunnel client from the pinned v0.0.23 GitHub release and checks the platform SHA-256 pinned in source.

Enter a runtime API key **only in the hidden local terminal prompt**. Use the Platform organization owning this tunnel and a principal with Tunnels Read + Use. Keep the key private. Never use an admin key. The launcher passes the runtime key to the tunnel client in memory via the child environment, outside command-line arguments. The key is not saved to the project.

- [Platform runtime API keys](https://platform.openai.com/settings/organization/api-keys)
- [Platform tunnel settings](https://platform.openai.com/settings/organization/tunnels)
- [OpenAI Secure MCP Tunnel documentation](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)

Wait for “Tunnel ready” and leave the window open. The installer in ChatGPT must discover the running MCP server. A healthy tunnel alone does not establish that the ChatGPT plugin is installed. The custom MCP connection uses Tunnel, with no additional server authentication for this isolated example. Do not connect client datasets to this demonstration. Public tools only read the seven fixed synthetic audits.

Ctrl+C terminates the local services and client. A restart regenerates all seven synthetic audits. Keep the computer awake and connected while using the plugin. The launcher does not configure startup services.

## Optional terminal use

On Linux or macOS, create and activate a Python 3.12 environment, then run the following in this directory.

```bash
python -m pip install -r requirements.lock
python secure_tunnel.py
```

Use python secure_tunnel.py --preflight to test local discovery and widget retrieval without an API key. The included preflight was exercised on Linux. Windows execution and authenticated tunnel readiness require validation on the target host.
