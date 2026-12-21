# Architecture

The browser uses React, TypeScript, Vite, Tailwind, a locally adapted shadcn-style Radix button and lazy-loaded Recharts. The widget bundles the official MCP Apps SDK into a single HTML resource. Both clients submit the same Config model through FastAPI. The Python MCP connector uses HTTP and derives an isolated capability for each authenticated private MCP token. Browser keys stay in session storage. Access between the two clients is deliberately separate.

## Demo flow

The default API materializes the seven catalog entries in memory using the same worker.execute function and validated synthetic input files. Public GET operations read fixed results. Public MCP tools map selection and retrieval to these reads. The demo never opens a customer database.

## Private flow

1. POST to /api/workspaces using multipart current, train and reference files, or send a demo key alone. Validation runs in a subprocess. Each workspace stores validated source bytes, roles, schema and hashes in SQLite.
2. POST a Config to /api/workspaces/{workspace}/runs. The API verifies the workspace key, validates role assignments, persists the run ID, and queues a bounded worker. Two workers serve up to six outstanding audits.
3. The worker reparses the immutable input bytes, calls audit_core.run and returns JSON. The API stores the completed report. A crash or resource overrun produces a failed status. Startup invalidates abandoned running jobs.
4. GET /api/workspaces/{workspace}/runs/{run} to poll. Use ?format=json or ?format=pdf on a completed job. The PDF reads the persisted result. No metric is recomputed during export.
5. GET /api/workspaces lists the caller's workspaces, schemas, defaults and history. DELETE /api/workspaces/{workspace} cascades to its reports. GET /api/health serves liveness.

Every private workspace request requires the Studio bearer credential and X-Workspace-Key containing 32–128 URL-safe characters. Generate 32 random bytes or more. The server records its SHA-256 digest. Keep the original secret outside logs and URLs. An unknown workspace and an inaccessible one both return 404.

## Independent engine

With packages on PYTHONPATH, import Config and run from audit_core. Pass current, config and optionally train and reference as Pandas dataframes with unique string headers. The engine receives normalized tables. Use apps.api.ingest.parse for parity with uploads. Module dispatch uses a fixed order. Avoid supplying NaNs as class names or identifier-like floats beyond reliable numeric precision. Each module can be selected independently. Error analysis belongs to Evaluation.

The service stores source bytes once and reloads bounded tables per run. This avoids external queues and model serving infrastructure. SQL engines, generic drift services and full model interpreters add little for these limits. Scaling beyond the configured limits calls for partitioned storage, durable jobs, per-tenant resource controls and explicit sampling designs.

