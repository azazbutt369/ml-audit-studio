# ML Audit Studio · private Team tunnel

Windows users can extract the archive, open the ml-audit-studio folder and run Start-ML-Audit.cmd. Use a trusted host with Python 3.12, pip and outbound HTTPS access. Leave ports 8111 and 8112 free. Node is unnecessary for the included widget build. For a rebuild use Node 24 and npm.

This launcher targets a configured OpenAI Secure MCP Tunnel in your Platform workspace. It starts a temporary synthetic-only database, installs locked Python dependencies in a local virtual environment and verifies that the MCP server returns the tools and bundled widget. It fetches the official OpenAI tunnel client from the latest GitHub release and checks the release SHA-256 digest.

Enter a runtime API key **only in the hidden local terminal prompt**. Use the Platform organization owning this tunnel and a principal with Tunnels Read + Use. Keep the key private. Never use an admin key. The launcher passes the runtime key to the tunnel client in memory via the child environment, outside command-line arguments. The key is not saved to the project.

- [Platform runtime API keys](https://platform.openai.com/settings/organization/api-keys)
- [Platform tunnel settings](https://platform.openai.com/settings/organization/tunnels)
- [OpenAI Secure MCP Tunnel documentation](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)

Wait for “Tunnel ready” and leave the window open. The installer in ChatGPT must discover the running MCP server. A healthy tunnel alone does not establish that the ChatGPT plugin is installed. The custom MCP connection uses Tunnel, with no additional server authentication for this isolated example. Do not connect client datasets to this demonstration. The tunnel runtime uses one shared synthetic-only connector identity.

Ctrl+C terminates the local services and client. A restarted session uses a fresh database. Keep the computer awake and connected while using the plugin. The launcher does not configure startup services.

## Optional terminal use

On Linux or macOS, create and activate a Python 3.12 environment, then run the following in this directory.

```bash
python -m pip install -r requirements.lock
python secure_tunnel.py --tunnel-id <your-tunnel-id>
```

You can alternatively set the `CONTROL_PLANE_TUNNEL_ID` environment variable or omit `--tunnel-id` to be prompted interactively.

Use python secure_tunnel.py --preflight to test local discovery and widget retrieval without an API key. The included preflight was exercised on Linux. Windows execution and authenticated tunnel readiness require validation on the target host.
