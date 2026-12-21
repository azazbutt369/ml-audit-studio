# Security and handling

Use only the read-only synthetic profile for demonstrations. The authenticated private profile is limited to authorized inputs on a dedicated host. Follow [deployment requirements](docs/DEPLOYMENT.md) before any customer data is processed. Keep loopback services private. No external AI inference, arbitrary model deserialization or filesystem path inputs are supported.

Use separate local service and connector secrets. Restrict .env, temporary storage, exports, SQLite and backups. Verify disk encryption and OS access controls independently. Base64 provides no encryption. Avoid sensitive group labels and row examples in shared reports. Audit results can contain identifying information. Never post a credential, database or client sample in an issue.

Report concerns privately to the maintainer with a minimal synthetic reproduction. For suspected exposure stop service access, isolate the host, revoke credentials, preserve approved evidence and follow the applicable incident process. The project has no multi-tenant security certification.
