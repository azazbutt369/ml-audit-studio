# Final Independent Release Audit: ML Audit Studio (v1.1)

**Audit Date:** 2026-12-13  
**Audited Target Directory:** `portfolio/ml-audit-studio-1.1`  
**Audit Posture:** Strictly read-only verification. All builds, test runs, and independent Python probes executed against an isolated scratch copy; zero source files, tests, lockfiles, or configurations in `portfolio/ml-audit-studio-1.1` were modified.

---

## 1. Executive Verdict

Remediation in ML Audit Studio v1.1 corrected the vast majority of the baseline analytical bugs, ingestion edge cases, and local service reliability defects. Point metrics match Scikit-learn and Statsmodels to machine epsilon (`<= 1.11e-16`), interventional binary SHAP matches `shap.LinearExplainer` with aligned positive-class log-odds (`2.22e-16`), null-aware/entity/ISO-8601 leakage detection works as specified, bounded XLSX stream repacking and native Windows Job Object limits execute cleanly, and local synthetic-only demo mode (`DEMO_ONLY=1`) isolates public reads from writes and private storage.

However, **neither Deployment Profile A (Private Professional Auditing) nor Deployment Profile B (Public Portfolio Demonstration) is cleared for unconditional release today**. Blocking technical regressions, Windows test reliability failures, missing distribution licensing (`LICENSE`), unverified container runtime and HTTPS ingress boundaries, and extreme statistical conservatism in the fairness screen prevent immediate sign-off. Git bundle provenance was subsequently verified after the initial folder review (Section 2).

### Summary of Final Decisions

| Question | Verdict | Key Controlling Evidence |
|---|---|---|
| **1. Private professional ML auditing tool (Profile A)?** | **Not approved as-is; conditional on code fixes and operator security provisioning.** | Raw uploaded datasets are stored in SQLite as Base64 plaintext (`apps/api/main.py:226-227, 369`); `PROTECTED_STORAGE=1` is an unverified assertion; Windows NTFS ACL checks are skipped (`apps/api/main.py:48-51`); `worker_env()` leaks subprocess `TEMP`/`TMP` outside the protected volume (`NEW-DEF-001`); and the fairness screen has near-zero statistical power for 15-20 percentage-point gaps at `n = 100-500` (`NEW-DEF-005`). |
| **2. Public synthetic-data portfolio demonstration (Profile B)?** | **Hold public launch (locally verified, externally unverified).** | Local `DEMO_ONLY=1` read-only isolation, 7 precomputed PDFs/reports, and 7 public MCP tools passed locally, but Docker images have never been built or run (`AUD-UNT-007`), no HTTPS reverse proxy, `Host` validation, per-client ingress rate limiting, or live abuse testing was verified, static assets `/` and `/assets/*` are unthrottled, fixed-window rate limiting permits 2x boundary bursts (`apps/access.py:44`), and no `LICENSE` file exists in `ml-audit-studio-1.1`. |
| **3. Remaining checks & controls before either deployment?** | **Mandatory technical fixes, OS/ingress controls, and provenance verification required.** | See Section 13 and Section 14 for the exact itemized checklists covering Profile A, Profile B, Windows, Docker, and live ChatGPT tunnel gates. |

---

## 2. Verified Git Revision and Repository Provenance

### Verified Git Bundle Provenance

The initial `portfolio/ml-audit-studio-1.1` directory arrived as a flat extracted snapshot with no `.git` directory. Subsequent inspection of the supplied Git bundle (`ml-audit-studio.bundle`, `923,170` bytes, SHA-256 `9a035e23e122555d3249e8b15c6e6a08294a4ed4063c0f21f086b43e7908e683`) in an isolated scratch clone confirmed `git bundle verify` passes (`The bundle records a complete history`, `is okay`) and verified every expected reference:

| Reference / Check | Expected Identifier | Verification Outcome |
|---|---|---|
| Target branch | `remediation/independent-audit` | **Verified** (`refs/heads/remediation/independent-audit`) |
| Expected HEAD | `3b6a8fe5d61c16dbaaf8c6b588f6fd03f0f5c4f8` | **Verified** (`2026-12-13 04:17:15 +0500`, `Document profile gates, evidence, provenance and remaining deployment limitations`) |
| Tested application-code commit | `3b765968873803ff1243f821b768fa661e7ff136` | **Verified** (`2026-12-13 04:15:46 +0500`, `Validate both profiles against independent references, repair quantile edges and record test evidence`) |
| Original baseline commit | `1477b84286c81bc8d70107bc9aed425a7522dc33` | **Verified** (`refs/heads/master`, `2026-12-13 03:56:40 +0500`, `Preserve supplied studio source snapshot (original index)`) |
| `git diff` confirming final doc commit (`3b765968..3b6a8fe5`) did not alter tested application code | Documentation + launcher guard only | **Verified:** 14 files changed (`+3299/-66`), consisting of 13 documentation/evidence files and 1 non-doc file (`Start-ML-Audit.cmd`, +2 lines adding the Python 3.12 version check, matching `docs/PRODUCTION_READINESS_REPORT.md:17`). Zero Python, TypeScript, test, lockfile, or Docker files changed. |
| Bundle history & tree equivalence | 8-commit linear chain vs `ml-audit-studio-1.1` | **Verified:** `1477b84` -> `820fbf7` -> `3327d16` -> `18dfefc` -> `9a83d60` -> `4a355e2` -> `3b76596` -> `3b6a8fe` (`72 files changed, 4338 insertions(+), 391 deletions(-)` from `1477b842` to `3b765968`). Comparing bundle `HEAD` (`3b6a8fe5`) against `portfolio/ml-audit-studio-1.1` showed **0 content differences** across all tracked files (aside from CRLF/LF checkout line endings and this audit report). |

### Independently Verified File-Level Provenance

1. **Preserved Original Audit Report:** SHA-256 of `docs/INDEPENDENT_AUDIT_REPORT.md` was independently computed as `24094ab8ff3029622b4751da9a9c12ebe042cb1b4714e7c07b0a39d1ecb23028`, matching the digest recorded in `docs/PRODUCTION_READINESS_REPORT.md:15`.
2. **Sibling Baseline Diff (`portfolio/ml-audit-studio` vs `portfolio/ml-audit-studio-1.1`):** Note that `1477b842` is a separate root commit from the sibling repository `portfolio/ml-audit-studio` (`main` at `b33a729`, `audit/project-audit` at `12ff09a`), which carries an MIT `LICENSE` file. File-by-file SHA-256 comparison against `ml-audit-studio-1.1` confirmed:
   - **39 files added in v1.1:** `validation.lock`, `apps/access.py`, `apps/api/demo.py`, `apps/api/limits.py`, `apps/api/fonts/DejaVuSans.ttf`, `apps/api/fonts/LICENSE.txt`, 3 new docs (`CORRECTED_AUDIT_METHODOLOGY.md`, `CORRECTION_LEDGER.md`, `PRODUCTION_READINESS_REPORT.md`), 24 evidence files under `docs/evidence/`, and 6 new test files (`test_acceptance.py`, `test_demo_wire.py`, `test_diagnostics.py`, `test_p0.py`, `test_science.py`, `test_security.py`).
   - **14 files present only in sibling baseline:** `LICENSE`, `docs/PROJECT_AUDIT.md`, and prebuilt static bundles (`apps/web/dist/*`, `apps/chatgpt/dist/widget.html`).
   - **42 modified files:** Core analytical engine, FastAPI backend, MCP server/widget, frontend React sources, tests, Docker/CI files, launchers, lockfiles, and documentation.
3. **Missing Distribution License in Bundle / v1.1 Snapshot:** Confirmed `LICENSE` is absent in both `ml-audit-studio-1.1` and bundle `HEAD` (`3b6a8fe5`), matching `README.md:51` ("No open-source licence has been selected for the original project") and `THIRD_PARTY_NOTICES.md:3`. Before publishing to GitHub, restore or select `LICENSE` (e.g., MIT from sibling `main`).

---

## 3. Summary of Supplied Correction Evidence

All 9 core documents (`INDEPENDENT_AUDIT_REPORT.md`, `CORRECTION_LEDGER.md`, `PRODUCTION_READINESS_REPORT.md`, `CORRECTED_AUDIT_METHODOLOGY.md`, `DEPLOYMENT.md`, `TESTING_STRATEGY.md`, `CHATGPT_INTEGRATION.md`, `README.md`, `IMPLEMENTATION_STATUS.md`) plus supporting docs and evidence files under `docs/evidence/` were reviewed and cross-checked against actual execution:

- **`docs/evidence/full.log` & `baseline.log`:** `baseline.log` records 46 passed in 58.41s (94.01% of 1,002 statements). `full.log` records 93 passed, 0 skipped, 4 warnings in 105.43s on Linux Python 3.12.16 (89.19% of 1,350 statements, 146 missed). Coverage gaps are visible inside `full.log` itself: `apps/api/limits.py` has `0%` (31/31 missed because it runs in worker subprocesses), `apps/api/demo.py` has `28%` (13/18 missed), and `apps/chatgpt/server.py` has `75%` (43/174 missed, including the ASGI `application` wrapper lines 350-375 covered only out-of-process).
- **`docs/evidence/build-final.log` & `portable-build.log`:** Document Linux Python 3.12.16, Node 24.24.0, npm 11.21.3, Chromium 158.0.8127.0, Ruff, TypeScript, and clean `requirements.lock` install. The Windows wheel check in `build-final.log:71-148` was an `uv pip install --dry-run` on Linux, not native Windows execution.
- **`docs/evidence/compose.log`:** Only `docker compose config --quiet` succeeded (`Compose configuration validated`). `docker` CLI was missing and the Docker daemon socket returned `permission denied`. No container image was built or started.
- **`docs/evidence/paired-null.log`, `calibration.py`, `before.txt`, `after.txt`, `reproduce.py`:** Independently executing `docs/evidence/calibration.py` reproduced `Counter({'inconclusive': 300})` and exact 95% CI `[0.0, 0.012220974694296421]`. Independently executing `docs/evidence/reproduce.py` reproduced all 14 probe lines of `docs/evidence/after.txt` (identical statuses, counts, and values within 1 ULP, e.g., `0.09139347691516808` vs `...6791`).
- **`docs/evidence/synthetic-credit.json` & `synthetic-credit.pdf`:** Independent parsing via `pypdf.PdfReader` confirmed all 35 of 35 finding IDs present in `synthetic-credit.pdf`, 9 flagged issues (`Q.missing`, `Q.outliers`, `Q.schema`, `Q.duplicate`, `D.value.annual_income`, `D.null.utilization`, `D.value.outcome`, `D.value.prediction`, `D.value.probability`), and zero occurrences of `"Passed"`.
- **`docs/evidence/demo.png`:** Visual inspection confirmed `Read-only demo` badge, disabled `Fixed audit` button, `35 Total checks`, `No issue detected 13`, `Issues 9`, `Inconclusive 5`, `Not tested 8`, and Recharts reference/current `Annual income` density curves.
- **`docs/evidence/resource.log`:** Reports Linux worker execution of a 20,000x60 ZSTD Parquet (`2,907,367` bytes) in `2.0762 s` with `277,884 KiB` peak RSS. Re-running `test_parquet_resource_boundary` natively on Windows completed in `13.047 s` under the Windows Job Object (with `peak_rss_kib` omitted on Windows per `apps/api/worker.py:39`).
- **`docs/evidence/subnormal-before.log`:** Accurately documents the Hypothesis-discovered `pd.qcut` interval validation crash on `[0.0]*19 + [2.225e-311]`, now resolved in `packages/audit_core/evaluation.py:202-213`.

---

## 4. Verification Matrix for All 22 Original Defects (`AUD-DEF-001` to `AUD-DEF-022`)

| ID | Original Finding | Corrected Implementation (`File:Lines`) | Independent Verification & Regression Assessment | Status |
|---|---|---|---|---|
| **AUD-DEF-001** | `L.rows` drops any row containing `NaN` | `packages/audit_core/profile.py:302-315` | Joint `pd.factorize(labels(col).where(col.notna()))` reserves code `-1` for missing positions and counts each evaluation row once. Verified via `test_p0.py::test_overlap` (50 matches with nulls, 0 matches against literal `"nan"`) and `reproduce.py`. | **Independently fixed and verified.** |
| **AUD-DEF-002** | `L.signal.*` misses binary string, multiclass numeric, AUC=1, nonlinear monotone, and multi-category leaks | `packages/audit_core/profile.py:210-258, 322-359` | Added Spearman (regression), `direction_free_auc` (binary), disjoint class ranges + 5-fold stratified `DecisionTreeClassifier` (`max_leaf_nodes=2*C, min_samples_leaf=3`) for multiclass, and vectorized LOO categorical balanced accuracy. All 5 original scenarios pass (`test_science.py::test_signal`). **However**, binary classification skips the CV decision tree (`profile.py:225-244`), so a 100%-separable symmetric quadratic binary leak (`y = (\|x\| > 0.6745)`) returns `direction_free_auc = 0.519` (`no issue detected`), whereas 3-class quadratic leakage returns `0.990` (`issue detected`). Categorical regression predictors remain `inconclusive`. | **Partially fixed.** |
| **AUD-DEF-003** | `L.time` drops mixed ISO-8601 timestamps | `packages/audit_core/profile.py:281-295, 309-321` | Enforces `format="ISO8601", utc=True`, tracks `evaluation_parse_failures` and `training_parse_failures`, preserves positive `hits` when incomplete, and avoids crashing on all-NaN training dates (`L.time -> inconclusive, training_rows=0`). Verified via `test_p0.py::test_time_entity` and custom all-NaN probe. | **Independently fixed and verified.** |
| **AUD-DEF-004** | Trapezoidal `pr_auc` inflates tied probability scores | `packages/audit_core/evaluation.py:62-63, 97` | Retired ambiguous `pr_auc` field; exposes `average_precision` as headline metric (`0.10` on constant score at 10% prevalence) and keeps `pr_auc_trapezoidal` (`0.55`) explicitly labeled on `curves`. Verified against `sklearn.metrics.average_precision_score` (`0.0` diff). | **Independently fixed and verified.** |
| **AUD-DEF-005** | Uncalibrated fairness cutoff (`63.2%` null FPR at `min_group=30`) | `packages/audit_core/evaluation.py:274-319` | `rate_screen()` applies simultaneous Bonferroni Clopper-Pearson intervals (`alpha/(2*G*K)`), flagging only if `max(lower) - min(upper) >= c.gap`. Null FP rate dropped to `0/300` (exact 95% CI `[0.0, 1.22%]`). **However**, independent 1,850-trial Monte Carlo evaluation shows severe over-conservatism: `0-1%` power for 15-20pp disparities at `n=100-200`, `28%` power for a 20pp gap at `n=500` (`N=1,000`), and `50/50 inconclusive` under the null at `n=1,600` (`N=3,200`) for non-trivial predictors. See Section 6. | **Partially fixed.** |
| **AUD-DEF-006** | Small subgroup masks 80pp disparity as `inconclusive` | `packages/audit_core/evaluation.py:283-319` | Evaluates eligibility per metric (`n >= c.min_group`), retains all rows for display, and prioritizes `flagged` (`lo >= c.gap`) over small-group `inconclusive`. Verified via `test_science.py::test_power_and_small_groups` and `test_edges.py::test_nulls_and_imbalanced_fairness`. (Note UI table column-drop regression `NEW-DEF-002` in `charts.tsx:242`.) | **Independently fixed and verified.** |
| **AUD-DEF-007** | Unauthenticated key minting & 60-workspace global DoS (`DEMO_ONLY` / UI auto-init) | `apps/api/demo.py:1-34`, `apps/api/main.py:42-51, 108-117, 230-235`, `apps/access.py:10-54` | `DEMO_ONLY=1` precomputes 7 immutable workspaces/reports/PDFs in memory without opening SQLite and rejects non-GET `/api/*` before body parsing (`403`). Private mode requires `STUDIO_ACCESS_TOKEN` bearer auth and `PROTECTED_STORAGE=1`. Verified locally (`test_security.py::test_public_profile`), though external reverse-proxy ingress, per-client rate limiting, and non-bursting window enforcement remain pending (`NEW-DEF-004`). | **Fixed but environment-specific verification pending.** |
| **AUD-DEF-008** | Drift BY FDR pool diluted by `p=1.0` zero-null and `<20` tests | `packages/audit_core/drift.py:76-78, 130-165` | Excludes `min(len(r), len(d)) < 20` and zero-pooled-variation missingness (`0 < u.sum() + v.sum() < len(r) + len(d)`) from BY family (`SKIP` with `"No pooled variation"`), while keeping valid `p=1.0` tests when variation exists. Verified against `scipy.stats.false_discovery_control` in `test_science.py::test_family_and_ks`. | **Independently fixed and verified.** |
| **AUD-DEF-009** | Single rare categorical cell aborts entire column drift test | `packages/audit_core/drift.py:13-29, 108-129` | Uses two-sided Fisher exact for 2-level sparse tables and 19,999 seeded fixed-margin `random_table` Monte Carlo TV draws for 3-128 levels (sorted index for row-order invariance; verified `int64` on Windows). Above 128 levels with sparse expected cells, retains TV and sets `p=None` (`inconclusive`, `"Sparse level limit"`). Verified in `test_science.py::test_target_and_sparse`, `test_acceptance.py::test_sparse_row_order`, and custom 135-level probe. | **Independently fixed and verified.** |
| **AUD-DEF-010** | `LogisticRegression` inverts log-odds/SHAP when `positive` sorts first | `packages/audit_core/adapter.py:47-56, 76` | Encodes `y.eq(positive).astype(int)` in both splits, rejects unknown classes, and labels output `positive + " log odds"`. Verified against `shap.LinearExplainer` with `"approve"`/`"reject"` (`2.22e-16` max abs diff). | **Independently fixed and verified.** |
| **AUD-DEF-011** | Broken models get `"no issue detected"` / `"Passed"` | `packages/audit_core/evaluation.py:107, 253`, `apps/api/report.py:59`, `apps/web/src/charts.tsx:94` | `E.prob` and `E.labels` emit `UNCLEAR` (`"inconclusive"`). PDF and UI replace `"Passed"` with `"No issue detected"`. Verified via `test_p0.py::test_descriptive`, `test_diagnostics.py::test_pdf_unicode`, `synthetic-credit.pdf`, and `demo.png`. | **Independently fixed and verified.** |
| **AUD-DEF-012** | `L.groups` fails across `int64` vs `string` entity IDs | `packages/audit_core/profile.py:296-300` | Applies `labels(...).str.strip()` and drops empty strings, matching `"1"` to `1` while preserving `"001"` leading zeros. Verified in `test_p0.py::test_time_entity` and `reproduce.py`. | **Independently fixed and verified.** |
| **AUD-DEF-013** | Direct `audit_core.run()` crashes on `±inf` | `packages/audit_core/__init__.py:28-57` | Sanitizes `±inf` to `NaN` across `current`, `train`, and `reference` while retaining original values in `inputs` SHA-256 digests and emitting `Q.nonfinite`. Verified via `test_science.py::test_schema_and_infinity`. (See `NEW-DEF-008` regarding module selection.) | **Independently fixed and verified.** |
| **AUD-DEF-014** | `ingest.parse` numeric coercion breaks `kind="text"` schema rules | `apps/api/ingest.py:67, 142`, `apps/api/worker.py:18-26`, `packages/audit_core/profile.py:18-35` | `profile()` validates text rules against canonical `labels(z)` independent of inferred numeric dtype, and `worker.py` passes declared `text_columns` from `rules` into `parse()`. Verified in `test_science.py::test_schema_and_infinity` and `test_acceptance.py::test_reproducibility_and_missingness`. | **Independently fixed and verified.** |
| **AUD-DEF-015** | Student-$t$ MAE CI goes negative on skewed errors | `packages/audit_core/evaluation.py:263-271, 373` | Replaced Student-$t$ with 1,000 seeded percentile bootstrap resamples on sorted absolute errors; returns `None` for `<2` rows or constant errors. Verified non-negativity (`test_science.py::test_skew`), though heavy-tailed `LogNormal(0, 1.5)` (`n=30`) empirical coverage is `81/100` (documented limitation). | **Independently fixed and verified.** |
| **AUD-DEF-016** | `R.stress` tests only `+c.stress` shifts | `packages/audit_core/adapter.py:186-193` | Evaluates both `sign in (1, -1)` (`Shift + col`, `Shift - col`). Verified via `test_science.py::test_boundary` (`Shift - x` degradation `1.0` vs `Shift + x` `0.0`). | **Independently fixed and verified.** |
| **AUD-DEF-017** | Stripped Windows worker env breaks user-site Python installs | `apps/api/main.py:162-189` | `worker_env()` allowlists `APPDATA`, `LOCALAPPDATA`, `USERPROFILE`, `WINDIR`, `PYTHONNOUSERSITE`. **Independently verified natively on Windows** with both `.venv312` (`Python 3.12.13`) and host `C:\Python314\python.exe`: both exited `rc=0` with valid JSON. (Separate `TEMP`/`TMP` containment issue logged as `NEW-DEF-001`.) | **Independently fixed and verified.** |
| **AUD-DEF-018** | `start()` semaphore leak & unguarded `sweeper()` thread death | `apps/api/main.py:93-100, 405-445` | Wraps `slots.acquire(False)` through `pool.submit` in `try/except BaseException` to release `slots` and mark run `failed`; `future.add_done_callback` releases on completion; `sweeper()` catches `sqlite3.Error`. Verified via `test_p0.py::test_slots[insert|submit]` and `test_sweep`. | **Independently fixed and verified.** |
| **AUD-DEF-019** | Forced `ks_2samp(method="asymp")` & missing target drift | `packages/audit_core/drift.py:50-57, 92-95` | Uses `ks_2samp(x, y, method="auto")` and includes `c.target` in drift checks (categorical for classification, numeric for regression). Verified in `test_science.py::test_family_and_ks` and `test_target_and_sparse`. | **Independently fixed and verified.** |
| **AUD-DEF-020** | Unscaled `Q.near` `round(2)` over-flags `[0, 1]` floats | `packages/audit_core/profile.py:162-171` | Uses median-centered IQR rounding (`0.001 IQR` multi-column, `0.00001 IQR` single-column, exact values when `spread == 0`). Verified scale invariance (`d` vs `d * 1e6`) in `test_diagnostics.py::test_scale` and `0` extra rows in `reproduce.py`. | **Independently fixed and verified.** |
| **AUD-DEF-021** | Float group IDs render as `"1.0"` when `NaN` exists | `packages/audit_core/evaluation.py:332-334`, `packages/audit_core/adapter.py:140-145` | Canonicalizes group labels with `labels()` after `dropna()` / preserving missing masks. Verified in `test_diagnostics.py::test_group_labels_and_variability` (`["1", "2"]`). | **Independently fixed and verified.** |
| **AUD-DEF-022** | Unescaped PDF metadata/`next_step` & raw JSON residual table in UI | `apps/api/report.py:12-22, 27, 42, 85, 88, 105`, `apps/web/src/main.tsx:102-120` | Embeds `DejaVuSans.ttf`, escapes unsupported glyphs via `printable()`, retains native Unicode PDF metadata, and renders residual histogram bins cleanly as interval/count rows. Verified via `test_diagnostics.py::test_pdf_unicode` and code inspection. (Note `test_browser.py::test_residual_view` timed out on Windows at 18s; see `NEW-DEF-003`.) | **Independently fixed and verified.** |

---

## 5. Verification Matrix for All 9 Original Risks (`AUD-RSK-001` to `AUD-RSK-009`)

| ID | Original Risk | Corrected Implementation (`File:Lines`) | Independent Verification & Gaps | Status |
|---|---|---|---|---|
| **AUD-RSK-001** | Single shared `MCP_WORKSPACE_KEY` with no `/mcp` auth | `apps/chatgpt/server.py:24-33, 342-375`, `apps/access.py:20-31` | Private `/mcp` requires distinct bearer tokens in `MCP_TOKENS` (disallowing equality with `STUDIO_ACCESS_TOKEN`) and derives per-token `X-Workspace-Key` via `hmac.digest(access_token, token, "sha256")`. Cross-token isolation verified in `test_security.py::test_private_wire_isolation`; public mode removes `import_dataset` and `delete_workspace` (`test_demo_wire.py::test_public_wire`). Multi-user internet private MCP (no OAuth/JWKS) remains explicitly out of scope. | **Independently fixed and verified.** |
| **AUD-RSK-002** | XLSX zip-header trust, missing Windows resource limits, ineffective POSIX `chmod` on NTFS | `apps/api/ingest.py:33-64`, `apps/api/limits.py:1-63`, `apps/api/main.py:47-51, 83` | `bounded_workbook()` streams at most `24 MiB` cumulative into a fresh stored-only `ZipFile`, checking `total <= item.file_size` and `total == item.file_size` (`test_security.py::test_archive_counter` passed). Native Windows Job Object (`limits.py`) was **independently tested and verified** (`sizeof(Basic)=64, sizeof(Extended)=144`, `ACTIVE_PROCESS=1` blocked child spawn with `WinError 1816`, `PROCESS_MEMORY` triggered `MemoryError`, `PROCESS_TIME` terminated loop with `0xC0000044`, and `test_parquet_resource_boundary` passed in `13.047 s`). **However**, Windows NTFS ACL enforcement is unimplemented (`main.py:48` checks `os.name == "posix"` only, and `icacls` confirmed inherited `SYSTEM`/`Administrators`/`OWNER RIGHTS` full access remains after `0o700`/`0o600`), and Parquet reads still rely on footer `total_byte_size` + worker 3 GiB cap. | **Partially fixed.** |
| **AUD-RSK-003** | Unpinned `/releases/latest` tunnel binary download | `secure_tunnel.py:27-66` | Pins `TUNNEL_CLIENT_VERSION = "v0.0.23"` and 6 platform SHA-256 digests; fails on checksum mismatch or unknown target. Verified in `test_security.py::test_pinned_tunnel` (live GitHub download of Windows binary not exercised). | **Independently fixed and verified.** |
| **AUD-RSK-004** | Unencrypted Base64 SQLite, missing WAL, raw error rows in exports | `apps/api/main.py:42-52, 68-91, 468-470` | Enables `PRAGMA journal_mode=WAL`, `secure_delete=ON`, `wal_checkpoint(TRUNCATE)`, `PROTECTED_STORAGE=1` startup gate, and `redact_examples=True` default on `?format=json` (`test_security.py::test_storage_gate`, `test_wal_retention`, `test_api.py::test_jobs_reports_isolation`). **However**, datasets remain Base64 plaintext in SQLite, `PROTECTED_STORAGE=1` cannot verify disk encryption, NTFS ACLs are unchecked on Windows, and `worker_env()` leaks `TEMP`/`TMP` to the host OS temp folder (`NEW-DEF-001`). | **Partially fixed.** |
| **AUD-RSK-005** | MCP `download()` SSRF / DNS-rebinding surface | `apps/chatgpt/server.py:150-217` | Resolves `socket.getaddrinfo(u.hostname, 443)`, rejects non-global/multicast/reserved/mapped/6to4 IPs (`test_security.py::test_dns`), pins IP via `httpx.URL.copy_with` (verified IPv4 and bracketed IPv6), disables redirects and env proxies, and passes `extensions={"sni_hostname": u.hostname}` (verified in `httpcore 1.0.9` `_connect` source as `server_hostname`). Note only `addresses[0]` is attempted (no IPv6->IPv4 fallback), and real signed ChatGPT attachment delivery and egress firewalls remain unverified. | **Fixed but environment-specific verification pending.** |
| **AUD-RSK-006** | 12.6s MCP timeout mismatch & 10 MB unbounded stdout buffer | `apps/api/main.py:192-215`, `apps/chatgpt/server.py:241-248, 281-286`, `apps/chatgpt/widget.js:120-125` | `bounded_process()` reads at most `maximum + 1` bytes from stdout, drops stderr to `DEVNULL`, and kills on 50s timer (`test_security.py::test_output_cap`). MCP returns `poll_after_seconds=2` + `next_tool="report_summary"` (`test_security.py::test_pending`), and `widget.js` polls 80x2s automatically. | **Independently fixed and verified.** |
| **AUD-RSK-007** | Missing ECE, MAPE zero explosion, U-shaped heteroscedasticity blind spot | `packages/audit_core/evaluation.py:78-82, 98, 193-196, 214-232` | Added 10-bin ECE, WAPE, sMAPE, and two-test Bonferroni Spearman spread screen (`p` and `\|p - median(p)\|`). Verified exact parity and detection of U-shaped and inverted-U (`tail_rho = -0.485, p = 5.1e-25`) heteroscedasticity; periodic W-shaped variance still passes (`tail_rho = 0.161`, documented limitation). | **Independently fixed and verified.** |
| **AUD-RSK-008** | Single-seed stress variance & surrogate ambiguity in UI | `packages/audit_core/adapter.py:90-105, 133-194`, `apps/web/src/main.tsx:145-162, 592-599` | Uses 5 seeded replicates (`seed..seed+4`) for random masking and Gaussian noise with sample SD (`ddof=1`), permutation SD (`ddof=1`), single-run deterministic shifts (`repeats=1, loss_sd=None`), and prominent `"Surrogate linear benchmark"` UI banners. Verified in `test_diagnostics.py::test_group_labels_and_variability` and `test_browser.py::test_web`. | **Independently fixed and verified.** |
| **AUD-RSK-009** | Incomplete CSP (`frame-ancestors`, `form-action`) & `crypto.randomUUID()` off HTTPS | `apps/web/src/lib.ts:87-90`, `apps/api/main.py:107-141` | Switched tab key generation to `crypto.getRandomValues(new Uint8Array(32))` and added `frame-ancestors 'none'; form-action 'self'` to normal responses. **However**, early middleware responses (`401`/`403`/`413`/`429` at `main.py:111-129`) bypass lines 131-140 and omit CSP/`X-Frame-Options`, and `413` omits `Cache-Control: no-store` and `X-Content-Type-Options: nosniff` (`NEW-DEF-007`). | **Partially fixed.** |

---

## 6. Independent Statistical Validation Findings

### 6.1 Reference Library Parity

Independent scripts run against `scikit-learn 1.8.0`, `scipy 1.17.0`, `statsmodels 0.15.0`, `fairlearn 0.15.0`, and `shap 0.54.1` confirmed:

- **Classification Metrics (`n=300` binary):** `accuracy`, `roc_auc`, `average_precision`, `log_loss`, and `brier` matched `sklearn.metrics` with `0.0` absolute difference; Wilson 95% lower bound matched `statsmodels.stats.proportion.proportion_confint` within `1.11e-16`.
- **Constant Score PR-AUC Fix (`n=100`, 10% prevalence, `s=0.5`):** Retired `pr_auc` is `None`/absent; `average_precision = 0.10`, `pr_auc_trapezoidal = 0.55`, and `ece = 0.40`.
- **Regression Metrics (`n=250`):** `mae`, `mse`, `rmse`, and `r2` matched `sklearn.metrics` to `0.0` difference; `wape_percent` and `smape_percent` matched manual closed-form numpy expressions to `0.0` difference.
- **Interventional Linear SHAP (`"approve"`/`"reject"`, `positive="approve"`):** `output = "approve log odds"`, `local_shap` matched `shap.LinearExplainer(..., maskers.Independent(Xs, max_samples=len(Xs)))` within `2.22e-16`.
- **Fairness Point Metrics & Intervals:** `test_acceptance.py::test_fairlearn_and_statsmodels` confirmed exact agreement with `fairlearn.metrics.demographic_parity_difference`, `equalized_odds_difference`, and `statsmodels` Wilson and Bonferroni Clopper-Pearson (`alpha=0.05/12`) intervals.

### 6.2 Fairness Conservatism and Practical Audit Sensitivity (`F.group`)

The readiness report highlights that all 300 null simulations at `n=60` per group returned `inconclusive` (`0/300` false positives) while `n=500` per group with a 40pp selection disparity flagged `100/100` times. To evaluate whether this conservatism preserves acceptable audit sensitivity in practice, **1,850 independent Monte Carlo trials** (`seed=20261213`, balanced labels `y=[0,1]*...`, `alpha=0.05`, `gap=0.10`, `min_group=30`) were executed across varying group counts (`G`), group sample sizes (`n`), and true population selection disparities (`Delta`):

| Groups (`G`) | Rows / Group (`n`) | Total `N` | True Selection Gap (`Delta`) | Trials | `issue detected` | `inconclusive` | `no issue detected` | Empirical Power / Behavior |
|---|---|---|---|---|---|---|---|---|
| 2 | 60 | 120 | 0.00 (Null) | 300 | 0 | **300** | 0 | 0.0% FP; cannot clear null |
| 2 | 100 | 200 | 0.00 (Null) | 100 | 0 | **100** | 0 | 0.0% FP; cannot clear null |
| 2 | 500 | 1,000 | 0.00 (Null) | 100 | 0 | **100** | 0 | 0.0% FP; cannot clear null |
| 2 | 1,600 | 3,200 | 0.00 (Null) | 50 | 0 | **50** | 0 | 0.0% FP; still `inconclusive` at `N=3,200` |
| 2 | 100 | 200 | 0.20 (2x threshold) | 100 | **1** | 99 | 0 | **1.0% power** |
| 2 | 100 | 200 | 0.30 (3x threshold) | 100 | **15** | 85 | 0 | **15.0% power** |
| 2 | 200 | 400 | 0.15 | 100 | **0** | 100 | 0 | **0.0% power** |
| 2 | 200 | 400 | 0.20 (2x threshold) | 100 | **1** | 99 | 0 | **1.0% power** |
| 2 | 200 | 400 | 0.30 (3x threshold) | 100 | **55** | 45 | 0 | **55.0% power** |
| 2 | 500 | 1,000 | 0.15 | 100 | **0** | 100 | 0 | **0.0% power** |
| 2 | 500 | 1,000 | 0.20 (2x threshold) | 100 | **28** | 72 | 0 | **28.0% power** |
| 2 | 500 | 1,000 | 0.25 | 100 | **78** | 22 | 0 | **78.0% power** |
| 2 | 500 | 1,000 | 0.40 (4x threshold) | 100 | **100** | 0 | 0 | **100.0% power** |
| 5 | 200 | 1,000 | 0.25 | 100 | **5** | 95 | 0 | **5.0% power** |
| 5 | 500 | 2,500 | 0.20 | 100 | **14** | 86 | 0 | **14.0% power** |
| 5 | 500 | 2,500 | 0.25 | 100 | **77** | 23 | 0 | **77.0% power** |

**Methodological Critique:**
1. **Why Sensitivity Is So Low:** `rate_screen()` (`evaluation.py:274-319`) stacks three conservative penalties simultaneously: (a) Bonferroni adjustment over `2 * G * K` tails (`K=4` for binary), (b) subtracting two separate individual Clopper-Pearson bounds (`max(lower) - min(upper)`) rather than computing a joint two-proportion difference CI (such as Newcombe-Wilson), which widens the interval by roughly $\sqrt{2}$, and (c) testing the superiority null $H_0: \Delta \le 0.10$ (`lo >= c.gap`) rather than testing $H_0: \Delta = 0$ paired with a practical threshold `gap >= 0.10`.
2. **Why `no issue detected` Rarely Triggers on Imperfect Models:** In `test_acceptance.py::test_precision_of_large_null`, `no issue detected` occurred at `n=1,600` (`N=3,200`) solely because the synthetic predictor was **100% accurate** (`p == y`), giving zero conditional variance (`TPR=1.0`, `FPR=0.0`) where Clopper-Pearson intervals shrink as $O(1/n)$. For any realistic imperfect classifier (`p ~ 0.5`, `SE ~ 1/sqrt(n)`), even `n=1,600` per group (`N=3,200`) yields `upper > 0.10` and returns `inconclusive` 100% of the time.
3. **Practical Implication:** A 40pp disparity at `n=500` is an extreme effect size (e.g., 30% vs 70% selection rate) and cannot be generalized as evidence of adequate audit sensitivity. For routine tabular disparities (15-25pp) at realistic subgroup sizes (`n=100-500`), `F.group` fails to flag 72-100% of true violations. While honest about uncertainty (`inconclusive`), the screen frequently acts as a blind spot unless disparities exceed 30pp or subgroup denominators exceed ~1,000+.

### 6.3 Additional Statistical & Algorithmic Checks

- **Leakage (`L.signal.*`):** Binary quadratic separation (`y = (|x| > 0.6745)`, 100% deterministic) scored `direction_free_auc = 0.519` (`no issue detected`) because `profile.py:225-244` restricts the 5-fold CV decision tree to `len(counts) > 2`. The identical quadratic pattern across 3 classes scored `cv_balanced_accuracy = 0.990` (`issue detected`). Categorical features under `task="regression"` skip association screening entirely (`inconclusive`).
- **Drift (`D.value.*`, `D.null.*`):** Verified exact `ks_2samp(method="auto")` alignment at `n=25`, proper BY `family_size` excluding zero-variation missingness (`D.null.a` skipped while `D.null.b` with `p=1.0` stays in family when both splits have 1 NaN), and `int64` dtype from `scipy.stats.random_table` on Windows. Sparse tables `> 128` levels (`135` levels tested) cleanly preserve `effect = 0.496` with `status = "inconclusive"` and `reason = "Sparse level limit"`.
- **MAE Bootstrap Coverage:** Non-negative bounds hold across all tested inputs; however, on heavy-tailed `LogNormal(0, 1.5)` errors (`n=30`, true MAE `3.080`), 100 independent trials achieved **81/100** empirical coverage (vs nominal 95%), confirming the methodology disclaimer that small-sample skewed percentile bootstrap intervals under-cover.
- **Heteroscedasticity (`E.spread`):** Correctly detects monotone, U-shaped, and inverted-U variance (`tail_rho = -0.485, p = 5.13e-25`), while periodic W-shaped variance (`0.2 + 2.0*sin(p)^2`) returned `no issue detected` (`tail_rho = 0.161, p = 0.0012 < alpha/2` but `|tail_rho| < 0.30`).

---

## 7. Test Suite and Build Execution Results

All checks ran in an isolated scratch copy (`venv312` with CPython `3.12.13`, `uv`-installed `validation.lock` and separately verified `requirements.lock`) on Windows x64 with Node `v26.15.0` (note host has Node 26 rather than documented Node 24 LTS), npm `11.21.3`, and Google Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`).

### Build, Dependency, and Lint Checks

| Check | Command | Result | Notes |
|---|---|---|---|
| Clean `validation.lock` install | `uv pip install -r validation.lock` + `uv pip check` | **Passed** | 73 packages installed (`pywin32==312`, `colorama==0.4.6`), zero dependency conflicts. |
| Clean `requirements.lock` install | `uv pip install -r requirements.lock` + `uv pip check` | **Passed** | 50 production packages installed in separate clean venv, zero conflicts. |
| Frontend & widget builds | `python studio.py build` | **Passed (`rc=0`)** | `apps/web`: 130 packages, 0 vulnerabilities, Vite built in 18.88s (`index-BeCK9s_F.js`, lazy `distribution-D5W0jhEo.js`); `apps/chatgpt`: 102 packages, `widget.html` bundled. |
| TypeScript check | `npm --prefix apps/web run lint` (`tsc --noEmit`) | **Passed (`rc=0`)** | Zero type errors. |
| Ruff lint & format | `ruff check` & `ruff format --check` | **Passed (`rc=0`)** | `All checks passed!`, `33 files already formatted`. |
| Tunnel local discovery | `python secure_tunnel.py --preflight` | **Passed (`rc=0`)** | `Local MCP discovery passed for 7 tools. Synthetic datasets only.` |

### Full Pytest Suite Reproduction (`93 collected, 0 skipped`)

```
python -m pytest -v --cov=packages/audit_core --cov=apps --cov-report=term-missing --cov-fail-under=80 --durations=10
```

- **Outcome on Native Windows:** **`91 passed, 2 failed, 0 skipped, 6 warnings in 449.10s (7m 29s)`**, **`89.04%` coverage** (`1,350` statements, `148` missed). All 12 test modules (`test_acceptance.py`, `test_api.py`, `test_audit.py`, `test_browser.py`, `test_demo_wire.py`, `test_diagnostics.py`, `test_edges.py`, `test_mcp.py`, `test_metrics.py`, `test_p0.py`, `test_science.py`, `test_security.py`) collected and executed with zero skipped tests.
- **Exact Breakdown of the Two Failures:**
  1. **`tests/test_browser.py::test_residual_view` — Deterministic Failure (2/2 runs failed: full run + isolated rerun):**  
     Timed out at `tests/test_browser.py:124` (`Timeout 18000ms exceeded waiting for get_by_text("Rows audited")`). Server logs confirm the frontend authenticated, called `POST /api/workspaces` (spawning parser subprocess 1) and `POST /api/workspaces/{id}/runs` (spawning worker subprocess 2 for the 2,400-row Credit risk demo), and finished polling 1-2s *after* Playwright's hardcoded `18000ms` page timeout (`tests/test_browser.py:16`) expired. On Windows, spawning two sequential Python subprocesses (importing Pandas/Scikit-learn/PyArrow + Job Object setup) exceeds 18s (consistent with `test_parquet_resource_boundary` taking `13.047 s` vs `2.0762 s` on Linux).
  2. **`tests/test_security.py::test_public_profile` — Flaky Failure (failed in full run, passed in isolated rerun):**  
     Failed at `tests/test_security.py:220` (`assert 429 in [200, 200, ...]`). The test issues `1 + 64 + 1 + 2 + 1 + 1 = 70` requests followed by `120` `GET /api/workspaces` calls (`190` total) against `Limit(peer=180, total=1800)`. Because `Limit.allow()` (`apps/access.py:44`) resets counts whenever `int(time.monotonic() // 60)` increments, crossing a 60-second clock boundary mid-loop resets `self.clients[host]` to 0, preventing `429` from ever triggering.
- **Interpretation of `89.19%` (Linux) / `89.04%` (Windows) Coverage:**  
  Coverage excludes TypeScript/React (`apps/web/src/*`), widget JS (`apps/chatgpt/widget.js`), launchers (`studio.py`, `Start-ML-Audit.cmd`), and code executed inside separate worker/server subprocesses: `apps/api/limits.py` reports `0%` (`31/31` missed), `apps/api/demo.py` reports `28%` (`13/18` missed), and `apps/chatgpt/server.py` reports `75%` (`43/174` missed). Direct out-of-band testing of `limits.py` was required to establish actual Windows enforcement.
- **Warnings Assessment (6 warnings):**  
  1 `StarletteDeprecationWarning` (`httpx2`), 1 `pydantic_settings` `IncompleteFieldDefinitionWarning` from `mcp 1.29.0`, and 4 `sklearn` `UserWarning`s in Hypothesis `test_row_order_and_duplication` when generated inputs yield constant single-class `y == p`. None mask silent calculation errors.

---

## 8. New Defects or Regressions

| ID | Severity | Location | Empirical Evidence & Impact | Status |
|---|---|---|---|---|
| **NEW-DEF-001** | **Medium** | `apps/api/main.py:52, 162-189` | **Worker `TEMP`/`TMP` leaks outside protected volume:** `main.py:52` sets `tempfile.tempdir = str(DB.parent.resolve())` in the parent API process, but `worker_env()` (`main.py:162-189`) copies `os.environ["TEMP"]` and `os.environ["TMP"]` directly into subprocesses. Verified in private mode: parent `tempfile.tempdir` pointed to `...\enc_vol`, while `worker_env()["TEMP"]` remained `C:\Users\azazb\AppData\Local\Temp`. Any library or OS spill in the worker writes to unencrypted host temp storage. | **New regression.** |
| **NEW-DEF-002** | **Medium** | `apps/web/src/charts.tsx:242`, `apps/web/src/main.tsx:138`, `packages/audit_core/evaluation.py:294` | **Fairness UI drops simultaneous bounds when first group is small, plus mislabeled table header:** `Table` derives column headers strictly from `Object.keys(rows[0])`. Verified with `groups=['tiny']*10 + ['A']*500 + ['B']*500`: `rows[0]` lacks `accuracy_simultaneous`, `selection_simultaneous`, `tpr_simultaneous`, and `fpr_simultaneous`, silently hiding all 4 simultaneous CI columns for eligible groups `A` and `B`. Conversely, when `rows[0]` is eligible, the table title still says `"Group evidence · 95% marginal intervals"` (`main.tsx:138`) even though simultaneous bounds (`alpha/(2GK)`) are displayed. | **New regression.** |
| **NEW-DEF-003** | **Medium** | `tests/test_browser.py:16, 124` (operational echo in `apps/chatgpt/server.py:281`) | **Windows browser E2E timeout:** `test_residual_view` failed 2/2 times on native Windows (`18000ms` timeout vs ~19-21s cold Python worker spawns). Also indicates Windows private-mode interactive UX regularly hits >12.6s (`server.py:281`) and triggers async polling. | **New regression.** |
| **NEW-DEF-004** | **Medium** | `apps/access.py:44`, `tests/test_security.py:220` | **Fixed-window rate limiter 2x burst & test flakiness:** `Limit.allow()` uses discrete minute buckets (`int(time.monotonic() // 60)`), allowing 360 requests per peer in <1s across a minute boundary and causing `test_public_profile` to fail intermittently whenever a minute rolls over mid-test. | **New regression.** |
| **NEW-DEF-005** | **Medium** | `packages/audit_core/evaluation.py:274-319`, `packages/audit_core/profile.py:225-244` | **Severe fairness under-powering & binary quadratic leakage blind spot:** `rate_screen()` achieves only `0-28%` power for 15-20pp disparities at `n=100-500` and stays `100% inconclusive` under the null at `n=1,600` (`N=3,200`) for non-trivial classifiers; `association()` skips the CV decision tree for binary targets, missing 100%-separable symmetric quadratic leaks (`direction_free_auc = 0.519`). | **New regression.** |
| **NEW-DEF-006** | **Low** | `Start-ML-Audit.cmd:16` | **Windows launcher fails on `uv`-installed Python 3.12:** `Start-ML-Audit.cmd` executes `py -3.12 -m venv .venv`, which failed on this host (`No suitable Python runtime found`) even though `Astral/CPython3.12.13` was installed via `uv` (`py -0p` lists `-V:Astral/CPython3.12.13`, not `-3.12`). | **New regression.** |
| **NEW-DEF-007** | **Low** | `apps/api/main.py:107-141` | **Missing security headers on early error responses:** Verified via `TestClient`: `403` returns from `guard()` lack `Content-Security-Policy`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`; `413` responses (`main.py:127`) additionally omit `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`. | **New regression.** |
| **NEW-DEF-008** | **Low** | `packages/audit_core/__init__.py:46` & repo root | **Cross-module finding leakage on `±inf` & missing `LICENSE`:** Passing `±inf` with `Config(modules=["Drift"])` (excluding `"Quality"`) still emits `Quality` finding `Q.nonfinite`, contradicting `definitions["evidence"]` ("Unselected modules are not tested"). Separately, `LICENSE` was removed compared to baseline, leaving distribution terms undefined (`README.md:51`). | **New regression.** |

---

## 9. Deployment Profile A: Private Professional Tool

Assessment for one trusted operator auditing authorized client datasets on a dedicated workstation:

1. **Encrypted Storage & NTFS/POSIX Access Controls (`Not Ready`):** Raw uploaded datasets are Base64-encoded plaintext inside `studio.sqlite` (`apps/api/main.py:226-227, 369`). `PROTECTED_STORAGE=1` is an operator self-attestation (`apps/api/main.py:43`), not cryptographic proof. On Windows, `DB.parent.mkdir(mode=0o700)` and `DB.chmod(0o600)` are no-ops against inherited NTFS ACLs (`icacls` empirically confirmed `NT AUTHORITY\SYSTEM`, `BUILTIN\Administrators`, and `OWNER RIGHTS` retained `(I)(F)` full control), and `apps/api/main.py:48` skips permission checks whenever `os.name != "posix"`.
2. **Temporary Files & Download Locations (`Gap Identified`):** Parent process sets `tempfile.tempdir` to `DB.parent`, but `worker_env()` leaks host `TEMP`/`TMP` (`NEW-DEF-001`). Browser-exported PDFs/JSONs save to the user's default browser download folder unless explicitly redirected to an encrypted volume.
3. **Backup, Snapshot, Swap & Crash Dump Handling (`External Operator Responsibility`):** SQLite WAL/SHM files, OS Volume Shadow Copies / Time Machine snapshots, pagefile/swap, hibernation files, and Windows Error Reporting crash dumps can persist plaintext client data outside `AUDIT_TTL`. None are controlled by the app.
4. **Data Deletion & Retention (`Working within App, Incomplete at Disk Layer`):** `TTL` (`1..604800s`), `PRAGMA foreign_keys=ON`, `PRAGMA secure_delete=ON`, `PRAGMA wal_checkpoint(TRUNCATE)`, startup sweeps, and `sweeper()` recovery (`apps/api/main.py:68-104`) work as designed. However, SSD wear-leveling, filesystem journaling, and backups require full-disk encryption and secure media disposal.
5. **Secret Storage & Rotation (`Adequate for Single Operator`):** Enforces 32-128 char secrets (`STUDIO_ACCESS_TOKEN`, distinct `MCP_TOKENS`), hashes `X-Workspace-Key` with SHA-256, and derives per-MCP-token workspace keys via HMAC-SHA256 keyed by `access_token`. Rotating `STUDIO_ACCESS_TOKEN` invalidates derived MCP keys (data must be deleted before rotating). Browser `sessionStorage` drops workspace credentials on tab close (intended, but risks stranded un-deleted workspaces until TTL).
6. **Worker Isolation & Resource Limits (`Verified Process Caps, No OS Sandbox`):** Windows Job Object (`35s` CPU, `1` active process, `3 GiB` process memory) and Linux `rlimit`s bound runaway parsers, and `bounded_process()` caps stdout at 10 MB and wall time at 50s. However, workers still execute under the host OS user account with full filesystem and network visibility (not a container/VM sandbox).
7. **Private MCP Auth & Cross-Workspace Isolation (`Verified for Trusted Local Tokens`):** Per-token HMAC derivation and uniform `404` responses (`test_security.py::test_private_wire_isolation`, `test_api.py::test_jobs_reports_isolation`) isolate workspaces across bearer tokens and tabs. No OAuth, user lifecycle, or audit trail exists.
8. **Report Exports & Sensitive-Data Exposure (`Partial Redaction Only`):** `?format=json` defaults to `redact_examples=True` (stripping `data.errors`), while UI live API fetches retain error examples and explicit `?redact_examples=false` exports them. Both PDF and redacted JSON still expose protected group labels, categorical domain values, column names, `local_row` inputs/SHAP contributions, and confusion distributions (`SECURITY.md:5`).

**Mandatory External Operator Provisioning Before Client Use:**
- Full-disk/volume encryption (BitLocker with TPM+PIN or LUKS/FileVault) covering `AUDIT_DB`, OS temp (`TEMP`/`TMP`), browser downloads, swap/pagefile, hibernation, and crash dumps.
- Explicit non-inherited NTFS ACLs (`icacls /inheritance:r` granting access strictly to the dedicated service user) on Windows, or `0700`/`0600` dedicated service-account ownership on POSIX.
- Exclusion of the protected directory from cloud sync (OneDrive/Dropbox) and unencrypted OS backups/snapshots.
- Firewall rules blocking external inbound access to `127.0.0.1:8111`/`8112` and outbound internet egress if `MCP_FILE_HOSTS` is unused.

---

## 10. Deployment Profile B: Public Portfolio Demonstration

Assessment for a public synthetic-data demonstration website:

1. **Fixed Synthetic Datasets Only (`Verified Locally`):** `DEMO_ONLY=1` (`apps/access.py:10-13`) materializes 7 fixed synthetic workspaces, reports, and PDFs in memory at startup (`apps/api/demo.py`, `apps/api/main.py:230-235`), never opens `studio.sqlite` (`test_security.py::test_public_profile`), and exposes identical read-only workspaces across all visitors regardless of `X-Workspace-Key`.
2. **Public Visitors Cannot Upload, Import, Modify, or Delete (`Verified Locally`):** `guard()` (`apps/api/main.py:112-113`) rejects every non-GET `/api/*` request with `403` before body parsing (`POST /api/workspaces`, `POST /api/workspaces/{id}/runs`, `DELETE /api/workspaces/{id}`). React UI hides upload/delete controls and disables `Run audit` (`forms.tsx:23, 74`, `main.tsx:431`).
3. **Public APIs Cannot Create Arbitrary Workspaces or Jobs (`Verified Locally`):** Confirmed via `test_security.py::test_public_profile` and `test_demo_wire.py::test_public_wire`.
4. **Public MCP Exposes Only Permitted Synthetic Reads (`Verified Locally`):** `apps/chatgpt/server.py:342-344` removes `import_dataset` and `delete_workspace`; `create_audit` returns existing catalog workspaces; `run_audit` rejects non-default configuration overrides (`server.py:277-278`); `test_demo_wire.py::test_public_wire` confirmed 7 read-only tools.
5. **Private MCP & Customer Datasets Not Internet-Accessible (`Unverified Externally`):** Relies entirely on deploying a separate disposable instance with `DEMO_ONLY=1`, no private volumes, no `STUDIO_ACCESS_TOKEN`/`MCP_TOKENS`, and not exposing private endpoints.
6. **Rate Limits & Resource Controls (`Incomplete for Public Ingress`):** App-level `Limit` (`180/1800` API, `120/1200` MCP) has three public-exposure gaps: (a) fixed-window resets allow 2x bursts across minute boundaries (`NEW-DEF-004`), (b) `uvicorn` runs with `--no-proxy-headers` (`proxy_headers=False`), so behind any reverse proxy `request.client.host` collapses to the proxy IP and one abusive user locks out all visitors via the `180/min` per-peer cap, and (c) static UI routes (`/` and `/assets/*`) bypass `guard()`'s `/api/` rate limit check (`main.py:109`).
7. **HTTPS, Ingress, Origin Restrictions & Security Headers (`Unverified / Gaps`):** The application serves plain HTTP only (TLS/HSTS must be provisioned at the edge). FastAPI `apps/api/main.py` performs **no `Host` header validation** (unlike MCP `TransportSecuritySettings`), and early error responses (`401`/`403`/`413`/`429`) omit CSP/`X-Frame-Options` (`NEW-DEF-007`).
8. **Unexpected Request Payloads (`Verified Locally`):** `guard()` checks `Content-Length` digits, rejects `Transfer-Encoding`, enforces `13 MiB` / `256 KiB` body caps with `413` (`main.py:118-129`), and returns generic `422` validation errors without stack traces (`main.py:144-151`).

**Conclusion:** Local loopback tests do **not** validate public deployment safety. Real container builds, a rate-limiting HTTPS reverse proxy (`Host` allowlist, TLS/HSTS, real client-IP throttling, static-asset caching/throttling, `4xx` header injection), and external HTTP abuse tests are mandatory before public launch.

---

## 11. Windows, Docker, and ChatGPT Verification

### A. Windows (Independently Executed)
- **Worker Subprocess Execution (`AUD-DEF-017`):** Independently verified `apps.api.main.worker_env()` and `python -m apps.api.worker` on both `venv312` (`Python 3.12.13`) and host `C:\Python314\python.exe` (`rc=0`, valid JSON).
- **Job Object Enforcement (`apps/api/limits.py`):** Independently verified struct sizes (`Basic=64`, `Extended=144`), `L.enforce()` success (`rc=0`), child process blocking via `JOB_OBJECT_LIMIT_ACTIVE_PROCESS=1` (`OSError: [WinError 1816]`), memory allocation limit (`MemoryError` caught at 256 MiB under 128 MiB limit), CPU process-time termination (`rc=-1073741756` / `0xC0000044`), and 20,000x60 Parquet execution inside the Job Object (`13.047 s`).
- **NTFS ACLs:** Confirmed via `icacls` that `mkdir(0o700)` and `chmod(0o600)` leave inherited `SYSTEM`, `Administrators`, and `OWNER RIGHTS` permissions intact on Windows.
- **Launcher (`Start-ML-Audit.cmd`):** Static inspection and `py -3.12` probe confirmed `py -3.12 -m venv .venv` fails when Python 3.12 is installed via `uv` (`NEW-DEF-006`).
- **Full Suite on Windows:** `91/93` passed (`test_residual_view` deterministic 18s timeout; `test_public_profile` minute-boundary flake).

### B. Docker (Environment Unavailable — Not Executed)
- **Environment Limitation:** Neither `docker` CLI nor Docker Desktop/daemon is installed on this Windows host (`docker` not recognized; `C:\Program Files\Docker\Docker\resources\bin\docker.exe` absent).
- **Static Configuration Audit:** `docker-compose.yml`, `apps/api/Dockerfile`, and `apps/chatgpt/Dockerfile` properly use multi-stage Node 24 + `python:3.12-slim` builds, non-root UID `10001` (`studio`), `cap_drop: ["ALL"]`, `no-new-privileges:true`, and loopback host ports (`127.0.0.1:8111-8112`). Notable static concerns for container testing: `studio` sets `mem_limit: 3g` while spawning up to 2 workers each requesting `RLIMIT_AS = 3 GiB`; `mcp` lacks `pids_limit` and a `healthcheck`; neither container sets `read_only: true`; and `data:/state` is mounted even in `DEMO_ONLY=1`.
- **Verification Verdict:** Actual container builds, startup, healthchecks, and API/MCP container smoke tests remain **Unverified**.

### C. ChatGPT Integration (Local Protocol Verified; Live Host Unavailable)
- **Verified Locally:** `secure_tunnel.py --preflight`, `test_mcp.py::test_wire` (9 private tools + widget resource), `test_demo_wire.py::test_public_wire` (7 public tools), and `test_browser.py::test_widget_host` (Chromium iframe MCP Apps bridge) all passed natively on Windows.
- **Unverified (Missing Credentials/Host):** No OpenAI tunnel ID, runtime API key, or ChatGPT developer account was available. Live `tunnel-client v0.0.23` execution, ChatGPT-hosted widget rendering, live ChatGPT tool discovery, and real signed HTTPS attachment delivery (`AUD-RSK-005`) were **not executed**.

---

## 12. Remaining Unsupported Capabilities (`AUD-UNT-001` to `AUD-UNT-007`)

| ID | Capability / Verification Area | Assessment & Evidence | Status |
|---|---|---|---|
| **AUD-UNT-001** | Drift PSI & additional divergence/distance metrics | PSI, Wasserstein, JS, and KL distances remain intentionally excluded (`drift.py`, `CORRECTED_AUDIT_METHODOLOGY.md`). | **Accepted and documented limitation.** |
| **AUD-UNT-002** | Empirical preprocessing & pipeline-code leakage detection | `L.Preprocessing` and `L.Validation` remain declarative metadata checks (`profile.py:364-386`). | **Accepted and documented limitation.** |
| **AUD-UNT-003** | Model-native explainability, adversarial robustness & intersectional fairness certification | Added signed regression bias (`evaluation.py:372`), while excluding TreeSHAP/KernelSHAP, adversarial attacks, causal claims, and legal certification (`README.md:38`, `CORRECTED_AUDIT_METHODOLOGY.md:40-46`). | **Accepted and documented limitation.** |
| **AUD-UNT-004** | FastAPI HTTP endpoints, background jobs & PDF/JSON export | `test_api.py` and `test_security.py` executed natively on Windows and passed (all 13 tests in `test_api.py` passed). | **Independently fixed and verified.** |
| **AUD-UNT-005** | Hypothesis property suite & edge integration suite | `test_metrics.py` (8 tests), `test_edges.py` (9 tests), and `test_acceptance.py` (10 tests) executed natively on Windows and passed with 0 skips. | **Independently fixed and verified.** |
| **AUD-UNT-006** | Streamable HTTP MCP server, React UI & widget E2E | `test_mcp.py` (1/1), `test_demo_wire.py` (1/1), `test_web`, and `test_widget_host` passed on Windows; however, `test_residual_view` failed 2/2 times on Windows at 18s timeout (`NEW-DEF-003`) and `charts.tsx:242` has `NEW-DEF-002`. | **Partially fixed.** |
| **AUD-UNT-007** | Container builds & live ChatGPT tunnel | Docker daemon and live OpenAI/ChatGPT tunnel environment were unavailable in both Astra's run and this audit. | **Not fixed.** |

---

## 13. Prioritised Release Blockers

### Priority 0 (Mandatory Before Profile A or Profile B Deployment)
1. **Git Bundle Provenance (`Section 2` — Verified / Closed):** Verified via `ml-audit-studio.bundle` (`1477b842`, `3b765968`, `3b6a8fe5`) with zero post-test edits to Python/TS/test/Docker code. Keep licensing reconciled (`LICENSE`) when merging to `main`.
2. **Container Build & Runtime Gate (`AUD-UNT-007`):** Build `apps/api/Dockerfile` and `apps/chatgpt/Dockerfile`, run `docker compose up -d --wait`, and execute API/MCP/browser smoke tests inside the container boundary.
3. **Profile A Storage & Temp Containment (`NEW-DEF-001`, `AUD-RSK-004`, `AUD-RSK-002`):** Override `TEMP`/`TMP` in `worker_env()` to `DB.parent`; independently provision and verify full-disk encryption, strict non-inherited NTFS ACLs (`icacls`), and encrypted swap/backup/download handling.
4. **Profile B Public Ingress & Licensing (`AUD-DEF-007`, `NEW-DEF-004`, `NEW-DEF-007`):** Deploy behind an HTTPS reverse proxy with TLS/HSTS, `Host`-header allowlisting, per-client sliding-window rate limiting covering static assets, security headers on error codes, external abuse testing, and an explicit `LICENSE` file.

### Priority 1 (Analytical & Test Reliability Fixes)
5. **Fairness Power & UI Table Consistency (`NEW-DEF-005`, `NEW-DEF-002`):** Address severe under-powering in `rate_screen()` (or publish explicit minimum detectable effect tables) and fix `charts.tsx:242` so leading insufficient groups do not hide `*_simultaneous` columns for eligible groups; align the `"95% marginal intervals"` table title.
6. **Binary Non-Monotone Leakage (`AUD-DEF-002` / `NEW-DEF-005`):** Enable CV tree / non-monotone association screening on binary classification targets in `profile.py:225-244`.
7. **Windows E2E & Launcher Reliability (`NEW-DEF-003`, `NEW-DEF-004`, `NEW-DEF-006`):** Increase Playwright timeout for cold Windows worker starts in `tests/test_browser.py`, make `test_public_profile` immune to 60s clock-rollover boundaries, and fix `Start-ML-Audit.cmd` Python 3.12 discovery.

### Priority 2 (Operational & ChatGPT Host Gates)
8. **Live ChatGPT Tunnel & Attachment Egress (`AUD-RSK-005`, `AUD-UNT-007`):** Verify live `tunnel-client v0.0.23`, ChatGPT-hosted widget rendering, and (if private attachments are ever enabled) real signed HTTPS attachment downloads and egress firewall rules.
9. **Module Scoping Hygiene (`NEW-DEF-008`):** Respect `config.modules` when emitting `Q.nonfinite` (or document it as a global pre-flight check).

---

## 14. Final Recommendation

1. **Is ML Audit Studio suitable as a private professional ML auditing tool (Profile A)?**  
   **No, not without remediation and workstation hardening.** While the analytical core (aside from binary quadratic leakage and extreme fairness conservatism), bearer authentication, SQLite WAL cleanup, and Windows Job Objects work reliably, `worker_env()` leaks temporary directories outside the protected volume (`NEW-DEF-001`), raw datasets remain Base64 plaintext in SQLite, Windows NTFS ACLs are not enforced by the app, and `F.group` cannot reliably detect 15-25pp disparities at typical audit sample sizes (`n = 100-500`). Fix `NEW-DEF-001` and `NEW-DEF-002`, account for `F.group` power limits, and complete full OS volume encryption and ACL provisioning before auditing client data.

2. **Is ML Audit Studio suitable for release as a public synthetic-data portfolio demonstration (Profile B)?**  
   **No; hold public launch.** Local loopback `DEMO_ONLY=1` read-only behavior is well-engineered and verified, and Git bundle provenance is now verified, but zero container runtime evidence (`AUD-UNT-007`), zero real HTTPS ingress/abuse testing, missing `Host` validation and static-asset/proxy-aware rate limiting (`apps/access.py:44`, `main.py:109`), and missing `LICENSE` in the raw snapshot block internet exposure.

3. **Required Environment-Specific Checks and Controls Before Either Deployment:**
   - **Before Profile A:** Verify BitLocker/LUKS encryption across `AUDIT_DB`, `TEMP`/`TMP`, downloads, swap, and crash dumps; enforce non-inherited NTFS ACLs (`icacls`) or POSIX `0700`/`0600`; patch `worker_env()` `TEMP`/`TMP`; block untrusted inbound/outbound host network access; validate `Start-ML-Audit.cmd` if used.
   - **Before Profile B:** Commit/preserve `LICENSE` (MIT); build and smoke-test Docker Compose containers (`studio` + `mcp`); deploy behind an HTTPS reverse proxy enforcing TLS 1.2+/HSTS, strict `Host` validation, real client-IP sliding-window rate limits on all routes, and full security headers on `4xx`/`5xx`; run live abuse tests against the public URL.
   - **Before Live ChatGPT Use:** Execute live `tunnel-client v0.0.23` startup with an authorized tunnel credential, verify tool discovery and widget rendering inside ChatGPT, and keep `MCP_FILE_HOSTS` empty unless signed HTTPS attachment delivery and egress firewalling are verified end-to-end.
