# Deployment profiles

## Local synthetic demonstration (default)

Use Python 3.12 and Node 24 with npm. Follow the README to build once. Start one API process using `python studio.py web` and optionally a second terminal with `python studio.py mcp`. The launchers bind 127.0.0.1 on ports 8111 and 8112. Leave DEMO_ONLY unset or set it to 1 in both services.

The API materializes seven fixed synthetic workspaces and reports in memory at startup, including PDFs. It never opens the private database. Reads have no per-visitor quota cost. Public writes, configuration changes and deletion are rejected before request body parsing. The public MCP server exposes seven read-only tools. create_audit opens an example and run_audit retrieves the existing result. Jobs cannot be created by anonymous visitors. Restarting regenerates synthetic reports, timestamps and run IDs.

## Private professional setup

This profile is for one trusted operator on a dedicated workstation. Follow these steps before importing any authorized data.

1. Prepare an encrypted, account-restricted volume for the database, temporary files, downloads, backups and snapshots. On POSIX use a dedicated owner-only directory (0700), owned by the service account. On Windows verify BitLocker or equivalent and restrictive NTFS ACLs, including inherited permissions. Do not use a shared or synced folder. Check crash dumps, swap and OS temporary storage separately. The storage declaration below is an operator attestation. The app cannot establish that the disk is encrypted.
2. Copy .env.example to .env locally with owner-only permissions. Set DEMO_ONLY=0, AUDIT_DB to an absolute path ending with studio.sqlite on the protected volume, and PROTECTED_STORAGE=1 only after verification. Set AUDIT_TTL between 1 and 604800 seconds. Default 86400. Leave MCP_FILE_HOSTS empty for local web uploads.
3. Run `python -c "import secrets; print(secrets.token_urlsafe(40))"` locally for each secret. Assign an independent STUDIO_ACCESS_TOKEN, then a separate comma-separated list of individually issued MCP_TOKENS only if starting private MCP. Never use an OpenAI key here. Keep values outside version control, chat, logs, URLs and the client build. Both services need matching profile and API token. The MCP process must be trusted.
4. Start the web service, open [Studio](http://127.0.0.1:8111), unlock with the local Studio token, then upload via Datasets. Use Datasets to delete workspaces before closing the tab. Session storage contains bearer and workspace credentials. Closing the tab can lose workspace access. Avoid shared browser profiles.
5. Private MCP clients must send their own Authorization Bearer token. Each token derives a distinct workspace capability using HMAC-SHA256 keyed by the service credential. Rotation changes access. Delete data before rotating and restart both services. The service credential grants access to the private web boundary. Do not issue it to remote users. These controls do not implement managed identities or tenant provisioning.

Use a single Uvicorn process per database. SQLite uses WAL, ten-second connection timeout, foreign keys and secure_delete. Raw files use Base64 encoding and remain plaintext at the application level. Expired records are immediately inaccessible by creation time, with cleanup at startup and every five minutes. Cleanup retries after transient SQLite failures and requests WAL truncation. Deleting a workspace cascades to runs. Active processes, WAL, freed filesystem blocks, backups and exports may retain data independently. Secure erasure requires storage lifecycle controls.

## Boundaries and operational limits

- Each private browser tab or connector identity can create 12 workspaces and 20 runs per workspace. A private installation caps storage at 60 workspaces. Set filesystem quotas too. Uploaded files are limited to 4 MiB each, 20,000 rows, 60 columns and 48 MiB per parsed frame. CSV, flat Parquet and first-sheet XLSX only. Never upload untrusted serialized models.
- POST requires Content-Length and rejects transfer encoding. Multipart limit 13 MiB, configuration and MCP requests 256 KiB. XLSX expansion has a cumulative 24 MiB budget. Each validated stream is copied to a new uncompressed in-memory archive before parsing.
- Two parser slots and six outstanding jobs with two audit threads. A worker has 50 seconds wall time, 35 CPU seconds, 3 GiB Linux address space or Windows process memory, and 10 MB stdout. These limits measure different resources. Windows setup uses a Job Object and fails closed if unavailable. Other worker OSes require Linux containers. The process still shares filesystem, network and OS identity. Only process authorized inputs in private mode.
- The public API limits workspaces and reports to 180 requests per peer per minute and 1,800 overall. MCP limits HTTP requests to 120 per peer and 1,200 overall. Fixed windows are process-local. A gateway may appear as a single peer. The application does not trust forwarded IP headers. Use independent per-client limits at the ingress. Rate limits are no substitute for volumetric abuse protection.
- Use 401 to diagnose missing credentials, 404 for an inaccessible or expired workspace, 413 for request size, 422 for input or assignment errors and 429 for capacity. Restarting marks interrupted jobs failed. Preserve original inputs and configuration to rerun.
- Downloads default to excluding individual error examples. The active private UI still displays them. Authorized JSON export with redact_examples=false includes them. Group names, evidence, labels and metadata can identify subjects even when the examples are removed.

## Public demonstration deployment gate

Use a disposable deployment containing only synthetic fixtures, no secrets or private volumes, DEMO_ONLY=1 and no configured file hosts. Serve over HTTPS behind a trusted, rate-limiting gateway with body, timeout, connection and bandwidth limits. Reject unexpected Host values and enforce process CPU, memory, disk, egress and concurrency limits. Restrict origins and set HSTS at the TLS edge. Publish only the web surface needed. Keep private MCP off the internet. The synthetic tunnel launcher is a separate read-only demonstration path.

Recheck through the actual ingress that public reads work, writes and imports are blocked, separate visitors get identical fixed reports, TLS and headers are correct, errors are safe, quotas remain effective and stress does not impact any private host. No public deployment was made during remediation. Managed identity, OAuth integration, tenant isolation, encryption verification, operational monitoring and independent security review remain separate work.

## Compose

Run from the repository root on a Docker-capable host.

```bash
docker compose config --quiet
docker compose build
docker compose up -d --wait
docker compose logs studio mcp
docker compose down
```

Default Compose uses loopback host mappings, an internal service URL, non-root accounts, dropped capabilities and resource limits. Studio uses /state/studio.sqlite. For a private container deployment provision an encrypted dedicated /state mount owned by UID 10001 with 0700 permissions before acknowledging storage protection. Never reuse a private volume or secrets in a public deployment. Standard Compose volume persistence is insufficient evidence of encryption. Run the UI and MCP checks again inside the deployment boundary. See [execution evidence](evidence/compose.log).
