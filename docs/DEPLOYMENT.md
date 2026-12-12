# Deployment

## Developer and single-user use

The README uses Python 3.12 and Node 24. The entry point loads .env and sets PYTHONPATH for both services. The API serves the built UI at / and binds loopback. For hot updates start the built API and use `npm --prefix apps/web run dev`. Vite proxies /api to port 8111.

Install only requirements.lock on a Python runtime host after the two Node builds. Keep apps/web/dist, apps/chatgpt/dist, apps/api, apps/chatgpt, packages and sample_data together. The connector needs the API at AUDIT_API. Keep both ports private. Use a single Uvicorn process per SQLite file. Each startup marks interrupted jobs failed.

## Compose

```bash
docker compose config --quiet
docker compose up --build
docker compose logs studio mcp
docker compose down
```

The API image includes the web build. The connector image includes the UI bundle. Both run under an unprivileged account. The named volume persists SQLite. Removing the volume permanently deletes remaining workspaces. Defaults map both ports to loopback. Container builds require access to npm, PyPI and base image registries. The local validation environment lacked Docker. The CI workflow includes a Compose build check.

## Demo boundary

Use a fresh database, DEMO_ONLY=1 and empty MCP_FILE_HOSTS. Serve the web app over HTTPS behind a rate-limited gateway with body limits. Restrict access to MCP separately. Provision explicit resource and disk quotas. Changing DEMO_ONLY does not purge older data. A new visitor creates a demonstration workspace, so a public deployment needs capacity planning beyond the default 60-workspace ceiling. Clear expired data and avoid caching API traffic.

## Limits and recovery

- The application accepts 13 MiB multipart requests and 256 KiB audit configuration requests with a Content-Length header. File limits are checked separately.
- Each owner can create 12 workspaces, each workspace 20 runs. User deletion revokes access and cascades to reports. Expiry defaults to 86,400 seconds from workspace creation. A sweep runs every five minutes and on startup.
- Linux subprocesses receive 35 CPU seconds, a 3 GiB address-space cap and a 50-second wall timeout. Other operating systems retain the timeout and input limits. Completed reports record worker wall time and Linux peak resident KiB.
- For 422 errors check types, column names, file sizes and repeated assignments. For 429 wait for capacity or remove old workspaces. For failed jobs try smaller inputs and inspect deployment resource limits. No partial results are presented as complete.
- A private multi-user rollout needs identity-aware authorization, database and worker isolation, encryption, operational logging with redaction, dependency patching, data-processing agreements and a privacy review.

