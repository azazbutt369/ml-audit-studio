# ML Audit Studio · production readiness

**Decision on 13 December 2026** — The corrected Linux build passed local analytical and integration checks. Neither client-data production use nor an internet-facing release has cleared all deployment gates.

| Profile | Decision | Evidence and open gates |
|---|---|---|
| Local synthetic evaluation | Verified on this Linux host | Real API, MCP tools and Chromium flows. Fixed public reads, blocked writes, no SQLite file. |
| Private professional | Conditional evaluation only | Linux ingestion, access isolation, report generation and deletion passed. Before any client use, verify the actual encrypted volume, ACLs, retention, backups, temporary storage, secret rotation and workload limits. Windows remains unverified. |
| Public portfolio | Hold public launch | Read-only demo and rate controls passed locally. Container execution, real HTTPS ingress, origin policy, end-to-end abuse testing and monitoring still require deployment evidence. |
| ChatGPT connection | Local protocol verified | Official MCP client, widget host harness and synthetic tool calls passed. No live authenticated tunnel, Team installation, signed attachment delivery or ChatGPT-hosted widget was verified. |
| Multi-tenant SaaS | Out of scope | No managed identity lifecycle, tenant infrastructure, key management, independently reviewed isolation or incident monitoring. |

## Baseline and scope

The entire supplied [independent report](INDEPENDENT_AUDIT_REPORT.md) is preserved verbatim. SHA-256 is 24094ab8ff3029622b4751da9a9c12ebe042cb1b4714e7c07b0a39d1ecb23028. It identifies Windows revision b33a729d21b981aecf4dcaed005e4fc3aa276098. This workspace arrived with an unborn master branch, 90 staged files, three untracked launcher files, no remote and no LICENSE. The available ZIPs matched the corresponding workspace files. The tunnel archive contained a workspace-specific launcher, unlike the sanitized revision described in the review. Equivalence to that revision cannot be established. Preserve the actual audited repository separately and reconcile differences before merging. No MIT grant was inferred from the report.

Master 1477b84 preserves the original staged snapshot. Branch remediation/independent-audit starts with 820fbf7, adding the report, verification evidence and portable launcher with the local identifier removed. The initial rerun used the unmodified tunnel archive in a separate temporary directory. Its SHA-256 is 9bc6a7fdbcb88b4f4da29356876d68f7cf7c9864d7932aa08aba6e6b7a087217. The final tested application code is in 3b76596. The release documentation commit includes a Python 3.12 version guard for the Windows batch launcher. Native Windows batch execution is outstanding.

## Evidence

| Check | Executed result |
|---|---|
| [Original suite](evidence/baseline.log) | 46 passed in 58.41 s, 94.01% of 1,002 statements, six warnings. Independent installation from dev.lock. |
| [Final suite](evidence/full.log) | 93 passed, zero skips, 105.43 s, 89.19% of 1,350 statements, 146 missed. Four warnings. Expanded denominator includes shared access code. |
| [Build and dependency checks](evidence/build-final.log) | Python 3.12.16, Node 24.24.0, npm 11.21.3, clean install of runtime and validation dependencies, both npm ci builds, TypeScript, Ruff and local MCP preflight. Windows x64 wheel resolution only. |
| [Independent comparisons](evidence/acceptance.log) | Ten tests passed including SHAP 0.54.1, Fairlearn 0.15.0 and Statsmodels 0.15.0. Existing metric and drift checks compare with Scikit-learn 1.8.0 and SciPy 1.17.0. |
| [HTTP and widget](evidence/demo-wire.log) | Local synthetic credit audit, 2,400 rows, 35 checks, supplied prediction accuracy 0.74917. Browser workflows include desktop and 390-pixel layouts. [Screenshot](evidence/demo.png). |
| [Stress boundary](evidence/resource.log) | 20,000 × 60 synthetic integer Parquet, 2,907,367 bytes, 2.0762 s measured inside one Linux worker, 277,884 KiB peak RSS. Same findings as in-process evaluation. This is one compressible dataset. |
| [Portable rebuild](evidence/portable-build.log) | Clean tracked-source export, both clients rebuilt, seven synthetic tools and widget discovered. |
| [Docker](evidence/compose.log) | Standalone Compose v2.39.4 validated the configuration. Full build attempted. Docker socket access was denied and no working daemon was available. No container-runtime claim. |

Python coverage excludes JavaScript, launcher scripts and separate interpreter execution. For example, the limit module runs in subprocesses outside parent coverage. The final warnings concern Starlette TestClient transport, a Pydantic MCP settings forward reference and two single-class Scikit-learn cases. Test execution used an external Chromium 158.0.8127.0 binary. CI now specifies Windows and Ubuntu jobs and a Linux Compose build and startup check. CI was not run remotely. See [reproduction instructions](TESTING_STRATEGY.md).

## Analytical checks and interpretation

The [ledger](CORRECTION_LEDGER.md) maps all 22 defects, nine risks, eight preserved controls and seven unsupported or unverified items. Across the 31 defect and risk rows, 27 are verified within the stated scope. Four require further environment-specific evidence. The original and corrected [before](evidence/before.txt) and [after](evidence/after.txt) probes use identical synthetic data. The null-aware split test found 50 previously missed matches. Constant scores at 10% prevalence now show AP 0.10 with the trapezoidal area 0.55 labeled separately. Evaluation without acceptance criteria remains inconclusive even when calculations succeed. The [synthetic PDF](evidence/synthetic-credit.pdf) was checked for all 35 finding IDs against the [JSON export](evidence/synthetic-credit.json). The nine flagged checks are screening results.

[Paired null simulation](evidence/paired-null.log) used the same 300 seeds in both versions, with 30 positive and 30 negative labels in each of two groups and independent fair coin predictions. The original flagged 190/300 (63.33%). The corrected screen flagged 0/300, with a two-sided exact 95% interval for that flag probability of 0–1.22%. **All 300 corrected results were inconclusive.** This illustrates conservative decision-making at small denominators. It establishes no fairness guarantee. With a 40 percentage-point population selection gap and 500 rows per group, 100/100 independent trials flagged (exact 95% lower limit 96.38%). The 80-point example remained visible with a tiny third group. These are scenario-specific results. Smaller disparities and correlated samples require further study.

Hypothesis exposed an additional [quantile formatting failure](evidence/subnormal-before.log). Numeric segment codes and retained edges passed the generated case and explicit regression test. Earlier assertions were updated for the new named PR diagnostic, bidirectional perturbations, valid sparse-drift inference and an identifiable accuracy gap despite an unavailable conditional metric. Held-out reference cases were kept separate from the demo generator. No thresholds were fit to the acceptance set.

## Open risks and unsupported capabilities

- AUD-DEF-017 and AUD-RSK-002 need native Windows worker execution, Job Object checks, user-site versus isolated environments, ACL validation and resource stress. Windows dependency resolution does not establish native behavior.
- AUD-RSK-004 requires actual encrypted-volume and deletion lifecycle evidence. SQLite stores Base64 plaintext. Redacted reports can still disclose labels and groups. A process boundary is weaker than a separate OS sandbox.
- AUD-RSK-005 has mock DNS and transport coverage. Real signed HTTPS delivery and independent network egress restrictions remain untested. Keep attachments disabled by default.
- AUD-UNT-007 remains open. Build the container images and exercise the real target host. The tunnel runtime credential was unavailable. No installation, external publishing or client data transfer was attempted in this remediation.
- Unsupported areas include PSI, pipeline-code verification, model artifact execution, native black-box explanations or stress tests, intersectional fairness certification and automatic causal conclusions. Sparse categorical drift above 128 levels with low expected counts is descriptive. Unsupported font glyphs use escaped representations. Complex script shaping has not been validated.
- The [methodology](CORRECTED_AUDIT_METHODOLOGY.md) documents conservative simultaneous intervals, FDR eligibility, benchmark-only results and other limitations. Use the [deployment checklist](DEPLOYMENT.md) before changing exposure or data classification.
