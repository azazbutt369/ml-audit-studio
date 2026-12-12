# Security and data handling

Treat all uploaded data, generated reports and credentials as private. This package is designed for trusted local use and isolated demonstrations.

- The browser generates a capability in session storage. SQLite stores a digest, original input bytes encoded as base64 and report JSON. Base64 provides no encryption. Use an encrypted private volume. Losing the tab key may make the data inaccessible until expiry.
- Browser and MCP owners are separate. Each MCP instance represents one principal. The default connector key changes on restart. An operator can set a random MCP_WORKSPACE_KEY for continuity.
- Uploads are parsed from byte streams. File names never determine storage paths. Controls include header, type, shape, cell, row, formula, archive-entry, compression-ratio, Parquet metadata and expansion limits. Archive contents are never extracted to caller-controlled paths. Model pickle, joblib and arbitrary Python execution are unsupported.
- Workers receive a reduced environment and bounded resources. A subprocess shares the service user and filesystem. Before accepting hostile inputs, add OS-level isolation, network egress controls, separate filesystems, external request throttling, and abuse monitoring. No claim of formal penetration testing is made.
- JSON can include group names, category values, class labels, row positions, residuals and predictions. Review before sharing. PDF summaries also contain potentially sensitive evidence. Deletion removes application records. Backups, downloaded exports, temporary operating-system files and an in-flight worker may persist separately.
- Set DEMO_ONLY=1 on a fresh database for synthetic-only intake. Disable attachment downloads by leaving MCP_FILE_HOSTS empty. Never log raw workspace keys or signed URLs. Use a trusted proxy only after review.

Report vulnerabilities privately to the repository maintainer using a minimal synthetic reproduction. Do not attach private client data.

