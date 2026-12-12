# Project Audit: ML Audit Studio

**Audit date:** 2026-12-13 (Asia/Karachi, UTC+05:00)  
**Repository:** `azazbutt369/ml-audit-studio`  
**Baseline commit (`main`):** `b33a729d21b981aecf4dcaed005e4fc3aa276098`  
**Audit branch:** `audit/project-audit`  
**Audit mode:** Read-only empirical verification and static/methodology review (no application code modified on the audit branch).

**Evidence labels used in this report:**
- **Tested:** Observed directly from command execution, test runs, or GitHub Actions logs during this audit.
- **Documented:** Observed directly in repository source code, configuration, or documentation files.
- **Open:** Not executed or verified in this audit environment (requires target infrastructure or live credentials).

---

## 1. Executive Summary & Readiness Matrix

ML Audit Studio is a deterministic tabular ML audit workbench combining an importable Python check engine (`packages/audit_core`), a FastAPI + SQLite job service (`apps/api`), a React + Vite frontend (`apps/web`), and a Streamable HTTP MCP connector with a bundled MCP Apps widget (`apps/chatgpt`). The codebase is clean, well-modularized, and backed by thorough unit, property, API, MCP wire, and Playwright browser tests.

| Scope | Verdict | Basis |
| --- | --- | --- |
| **Core Python audit engine (`audit_core`)** | **Ready** (with documented statistical limits) | **Tested:** 94-100% module coverage; deterministic outputs; closed-form linear SHAP and Hypothesis property checks pass. **Documented:** Several methodological constraints (Section 5) require awareness for high-stakes tabular audits. |
| **Local single-user web & MCP studio** | **Ready (Linux); Conditionally Ready (Windows)** | **Tested:** Linux CI passed end-to-end (`run 49033208176`). On Windows, `secure_tunnel.py --preflight` passed (9 MCP tools), and 45/46 tests passed in the combined run with `test_web` passing on isolated rerun (56.03 s) after hitting an 18 s Playwright cold-start timeout in the combined run. |
| **Public demo / multi-tenant deployment** | **Not Ready (Blocked without hardening)** | **Documented:** Unencrypted base64 storage in SQLite, global 60-workspace quota exhaustion risk, lack of per-tenant OS/filesystem isolation, and Windows `RLIMIT_*` omission (Section 4). Matches the repository's own single-user boundary warning in `README.md` and `SECURITY.md`. |
| **Containerized runtime & live ChatGPT connector** | **Build Verified / Runtime Open** | **Tested:** `docker compose config --quiet && docker compose build` passed in GitHub Actions CI. **Open:** Live `docker compose up` runtime, authenticated OpenAI tunnel session, and ChatGPT workspace connector installation remain unverified. |

---

## 2. Audit Scope, Baseline Commit & Host Environment

### Pre-Publish Baseline Changes Applied to `main` (`b33a729`)
Prior to publishing `main` to GitHub, the following sanitization and licensing updates were applied and verified:
1. Added root `LICENSE` (MIT License, Copyright 2026 Azaz Butt).
2. Removed hardcoded OpenAI tunnel identifier (`tunnel_6b1dbf415f3481918329f19b1dc3a539`) from `START-HERE.md` and `Start-ML-Audit.cmd`, replacing it with `<your-tunnel-id>` documentation and `CONTROL_PLANE_TUNNEL_ID` environment variable / interactive prompt fallback. Verified zero remaining matches across the repository.
3. Updated `README.md` and `THIRD_PARTY_NOTICES.md` to reference the MIT `LICENSE`.

### Environments Compared

| Environment | OS / Platform | Python | Node / npm | Browser / Docker |
| --- | --- | --- | --- | --- |
| **GitHub Actions CI (`run 49033208176`)** | `ubuntu-latest` (Linux) | `3.12` | `24` | Playwright Chromium (`--with-deps`); Docker Compose build verified |
| **Local Audit Host** | Windows (`win32`) | `3.12.13` (Astral/uv CPython; `py -3.12` absent) | `v26.15.0` / `11.21.3` | System Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`); Docker CLI absent |
| **Repo Baseline (`docs/VALIDATION_RESULTS.txt`)** | Linux (`python 3.12.16`) | `3.12.16` | `24.24.0` / `11.21.3` | `@sparticuz/chromium`; Docker CLI absent |

---

## 3. Empirical Verification Results

### Executed Checks (`Tested`)

| Check | Environment | Outcome | Measured Details |
| --- | --- | --- | --- |
| **GitHub Actions `Validation` (`49033208176`)** | Ubuntu (`main` @ `b33a729`) | **Passed** | All 11 steps succeeded in ~2m52s (`2026-12-12T22:15:35Z` to `22:18:29Z`), including `dev.lock`, Playwright Chromium, Ruff, `studio.py build`, `apps/web` lint, `pytest` with `>=80%` coverage gate, and `docker compose config --quiet && docker compose build`. |
| **Dependency install (`pip install -r dev.lock`)** | Windows (`.venv`, Python 3.12.13) | **Passed (with cross-platform delta)** | Installed all `dev.lock` pins cleanly plus 2 Windows-conditional dependencies (`pywin32-312`, `colorama-0.4.6`) resolved by `mcp`/`pytest`. |
| **`ruff check apps packages tests sample_data studio.py`** | Windows | **Passed** (exit `0`) | `All checks passed!` |
| **`ruff format --check apps packages tests sample_data studio.py`** | Windows | **Passed** (exit `0`) | `23 files already formatted` |
| **Frontend build (`apps/web`: `npm ci`, `tsc --noEmit && vite build`, `npm run lint`)** | Windows (Node `v26.15.0`) | **Passed** (exit `0`) | 130 packages installed, 0 npm audit vulnerabilities, 2,299 modules transformed in 21.77s (`index-BIFZPokp.js` 288.97 kB, lazy `distribution-Vet5uXXh.js` 460.24 kB). |
| **Widget build (`apps/chatgpt`: `npm ci`, `node build.mjs`)** | Windows (Node `v26.15.0`) | **Passed** (exit `0`) | 102 packages installed, 0 npm audit vulnerabilities, single-file `dist/widget.html` built cleanly. |
| **Full `pytest` + coverage (`--cov-fail-under=80`)** | Windows (Chrome via `CHROMIUM_PATH`) | **45 passed, 1 failed** (272.97s, 6 warnings) | **93.81% statement coverage** (`1,002` statements, `62` missed; vs `94.01%` / `60` missed in Linux `VALIDATION_RESULTS.txt`). Only failure was `tests/test_browser.py::test_web`, which timed out at 18,000 ms waiting for `"Rows audited"` while the cold Windows worker subprocess finished right as teardown began. |
| **Isolated rerun (`pytest -q tests/test_browser.py::test_web`)** | Windows (Chrome via `CHROMIUM_PATH`) | **Passed** (exit `0`) | `1 passed in 56.03s`, confirming cold-start subprocess latency on Windows rather than a functional defect. |
| **`secure_tunnel.py --preflight`** | Windows | **Passed** (exit `0`) | `Local MCP discovery passed for 9 tools. Synthetic datasets only.` Validates the Windows preflight path previously listed as unverified in `START-HERE.md:26`. |

### Coverage Delta (`Tested` Windows vs `Documented` Linux)
- `packages/audit_core`: `base.py` 100%, `evaluation.py` 98%, `adapter.py` 96%, `__init__.py` 95%, `drift.py` 94%, `profile.py` 94% (identical to Linux baseline).
- `apps/api`: `report.py` 99%, `ingest.py` 97%, `main.py` 90%, `worker.py` **75%** (8 missed vs 6 missed / 81% on Linux because `worker.py:31-36, 41-46` only runs `resource.getrusage` and `setrlimit` on Linux).
- `apps/chatgpt/server.py`: 88% (identical to Linux baseline).

### Remaining Unverified Scope (`Open`)
- Live container startup and inter-service networking via `docker compose up` (only `docker compose config` and `docker compose build` ran in CI).
- End-to-end authenticated `secure_tunnel.py` execution against OpenAI's tunnel-client release and a live ChatGPT workspace account.
- Automated `import_dataset` download from a live external HTTPS `MCP_FILE_HOSTS` endpoint (tested only via `httpx` mocks in `tests/test_edges.py`).
- External penetration testing or multi-tenant load testing.

---

## 4. Security, Privacy & Isolation Audit

### Strengths Observed (`Documented`)
- **Zero model deserialization:** `apps/api/ingest.py` parses only UTF-8 CSV, flat Parquet (extension types disabled, Thrift limits enforced, schema metadata stripped), and formula-free XLSX (rejecting `.bin`, `.xlsm`, `externallinks`, path traversal, zip bombs >150x compression or >24 MiB uncompressed, and formula/error cells `f`/`e` at `ingest.py:41-70`). Pickle/joblib artifacts are rejected.
- **Subprocess environment stripping:** `apps/api/main.py:124-155` runs parsing and `audit_core.run` in a child subprocess with a minimal allowlisted environment and single-threaded BLAS variables, bounding stdout at 10 MB and runtime at 50 s (`main.py:153-156`).
- **Per-principal key separation & strict headers:** Workspace keys require 32-128 URL-safe chars and are stored only as SHA-256 digests (`main.py:118-121`). Browser and MCP servers use separate keys (`apps/chatgpt/server.py:19`). Responses enforce `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, and disable OpenAPI docs (`main.py:40, 96-104`).
- **Safe tunnel runtime secret handling:** `secure_tunnel.py:81-82, 182-223` strips `OPENAI_ADMIN_KEY`, reads the runtime key via hidden `getpass`, passes it in a minimal child env via `env:CONTROL_PLANE_API_KEY`, and deletes it from memory after startup.

### Security & Isolation Findings

| ID | Severity | Location | Finding & Impact |
| --- | --- | --- | --- |
| **S1** | **High** | `apps/api/worker.py:41-46` | **OS resource limits are Linux-only.** `RLIMIT_CPU` (35 s), `RLIMIT_AS` (3 GiB), and `RLIMIT_CORE` (0) are skipped when `not sys.platform.startswith("linux")`. On Windows or macOS, a crafted file hitting the 48 MiB DataFrame memory ceiling or triggering expensive sklearn/scipy allocations has no OS memory cap, bounded only by the 50 s parent `subprocess.run` timeout (`apps/api/main.py:153`). |
| **S2** | **Medium** | `apps/api/main.py:36, 59, 63, 288` | **Unencrypted base64 storage & POSIX-only file permissions.** Uploaded source files are stored as base64 in SQLite (`files TEXT`), which provides no encryption at rest. Furthermore, `mkdir(mode=0o700)` and `DB.chmod(0o600)` do not restrict NTFS ACLs on Windows, leaving `.private/studio.sqlite` readable by any user covered by inherited folder ACLs. |
| **S3** | **Medium** | `apps/api/main.py:71-78, 276` | **Fragile TTL sweeper & global workspace DoS vector.** The background `sweeper()` daemon thread runs `cleanup()` inside an infinite loop without `try/except`; a single transient `sqlite3.OperationalError` (e.g., database locked beyond 10 s) terminates TTL cleanup for the life of the process. Additionally, the global 60-workspace cap (`main.py:276`) allows any anonymous caller generating 5 distinct keys (12 workspaces each) to exhaust capacity if exposed beyond localhost. |
| **S4** | **Medium** | `apps/chatgpt/server.py:122-168` | **Missing resolved-IP validation in MCP attachment download.** `download()` strictly requires `https`, exact `MCP_FILE_HOSTS` netloc match, no credentials/custom port, and `follow_redirects=False`. However, it does not resolve DNS before connecting or block loopback/private/link-local IPs (`127.0.0.0/8`, `10.0.0.0/8`, `169.254.0.0/16`), leaving DNS-rebinding or misconfigured host allowlists unguarded at the socket layer. |
| **S5** | **Low** | `apps/api/main.py:83-94, 102` | **Middleware status code & CSP tightening.** POST requests missing `Content-Length` (or using `Transfer-Encoding`) return HTTP `413` (`main.py:92-94`) rather than `411`/`400`. The CSP header (`main.py:102`) includes `style-src 'self' 'unsafe-inline'` and lacks `frame-ancestors 'none'` (relying only on legacy `X-Frame-Options: DENY`). |
| **S6** | **Low (Remediated)** | `START-HERE.md`, `Start-ML-Audit.cmd` | **Hardcoded workspace tunnel ID.** A specific OpenAI tunnel ID (`tunnel_6b1dbf415f3481918329f19b1dc3a539`) was embedded in both files. Replaced with `<your-tunnel-id>` and `CONTROL_PLANE_TUNNEL_ID` fallback prior to pushing `main`. |
| **S7** | **Low** | `secure_tunnel.py:34-61` | **Dynamic release trust & POSIX chmod.** `release()` fetches the latest `openai/tunnel-client` tag and verifies the zip against the GitHub API's `digest` field rather than a pinned version + hardcoded SHA-256 in the repo. `binary.chmod(0o700)` is a no-op for NTFS ACLs on Windows. |

---

## 5. ML Methodology, Statistical Rigor & Reproducibility Audit

### Strengths Observed (`Documented`)
- **Disciplined claim framing:** Every finding separates `status` (`issue detected`, `no issue detected`, `inconclusive`, `not tested`), measured `evidence`, `reference` threshold, `method`, `limitations`, and `next_step` (`packages/audit_core/base.py:156-197`). Report counts are never aggregated into a misleading scalar score.
- **Multiplicity & denominator awareness:** Drift checks apply Benjamini-Yekutieli FDR control (`false_discovery_control(..., method="by")`) across all eligible shift tests (`packages/audit_core/drift.py:96-97`). Fairness checks explicitly flag groups below `min_group` (default 30) as `inconclusive` (`packages/audit_core/evaluation.py:276-290, 313-318`).
- **No train/eval leakage in auxiliary adapter:** Imputation medians and `StandardScaler` parameters are fit strictly on `train` before transforming evaluation rows (`packages/audit_core/adapter.py:52-61`).

### Methodology Findings

| ID | Severity | Location | Finding & Analytical Impact |
| --- | --- | --- | --- |
| **M1** | **High** | `packages/audit_core/profile.py:220, 236-239, 254-329` | **Leakage detection blind spots.** (1) `L.time` (`line 237`) only checks `eval_time <= max(train_time)` with no configurable embargo/outcome-horizon purge window, missing post-cutoff label-window overlap in churn/credit/survival tasks. (2) `L.rows` (`lines 220, 239`) drops any row containing a null in any feature (`dropna()`) before computing `MultiIndex.isin`, so duplicate rows with missing fields pass silently; cross-split near-duplicates are also unchecked (unlike `Q.near`). (3) `L.signal.*` (`lines 254-302`) uses univariate linear Pearson correlation or low-cardinality NMI (`nunique <= len/4`), missing non-linear/monotone proxies (Spearman) and multivariate/interaction leakage. (4) `L.Preprocessing` and `L.Validation` (`lines 307-329`) rely solely on user-declared dropdowns without fit-provenance hashes. |
| **M2** | **Medium** | `packages/audit_core/evaluation.py:58-95, 179-243` | **Missing summary calibration metrics & interval coverage.** `probability()` emits 10-bin reliability tables, Brier score, and log loss, but does not compute Expected Calibration Error (ECE) or Maximum Calibration Error (MCE). Only `accuracy` carries a 95% Wilson CI (`line 142`); ROC-AUC, PR-AUC, F1, Brier, and regression MAE/RMSE/R² have no bootstrap or analytical confidence intervals. Note also that top-level `pr_auc` aggregates trapezoidal `precision_recall_curve` area (`line 62`), which differs from `average_precision` under ties/step changes (both are saved in `curves`, only `pr_auc` is promoted to `metrics`). |
| **M3** | **Medium** | `packages/audit_core/drift.py:70, 118-146` | **KS approximation under ties & descriptive-only performance shift.** `ks_2samp(x, y, method="asymp")` (`line 70`) relies on the continuous asymptotic distribution even for small samples (`n >= 20`) or discretized numeric columns with heavy ties (documented in `method`, but `method="auto"` or tie warnings are not used). `D.performance` (`lines 128-146`) emits raw accuracy/MAE delta as `inconclusive` with no bootstrap CI or two-sample hypothesis test. |
| **M4** | **Medium** | `packages/audit_core/evaluation.py:246-332` | **Unadjusted marginal fairness intervals & regression gap.** Fairness intervals use unadjusted marginal 95% Wilson (classification) or Student t (regression) intervals across up to 30 groups without simultaneous/Bonferroni adjustment, increasing family-wise false positives across multi-group comparisons. Intersectional subgroup combinations are unsupported, and `mae_gap` in regression always resolves to `inconclusive` (`line 318`). |
| **M5** | **Low-Medium** | `packages/audit_core/adapter.py:29-33, 55, 83, 127-174` | **Restrictive linear benchmark scope & single-seed stress.** `adapter()` aborts both `Explainability` and `Robustness` if any selected feature contains non-numeric strings (`lines 29-33`), rather than encoding or restricting to numeric features cleanly. Default regularization (`LogisticRegression` `C=1.0`, `Ridge` `alpha=1.0`) is fixed without CV tuning. Linear SHAP (`line 83`) assumes feature independence (`correlational` vs `interventional` caveat documented), and `R.stress` evaluates a single RNG realization (`c.seed`) with positive-only feature shifts (`+c.stress`, `line 172`). |

---

## 6. Architecture, Operations, CI/CD & Licensing Review

### Container & CI/CD Review (`Documented` / `Tested`)
- **Dockerfiles (`apps/api/Dockerfile`, `apps/chatgpt/Dockerfile`):** Both use clean multi-stage builds (`node:24-bookworm-slim` -> `python:3.12-slim`), install from `requirements.lock`, and drop privileges to non-root user `studio` (`uid 10001`). Both omit `.dockerignore`-excluded `tests/` and `docs/`.
- **Compose (`docker-compose.yml`):** Binds both ports strictly to `127.0.0.1`, sets `no-new-privileges:true`, and uses a named volume for SQLite. **Gap (O1):** Service `studio` sets `pids_limit: 256` and a `healthcheck`, whereas service `mcp` sets `mem_limit: 1g` but omits both `pids_limit` and `healthcheck`.
- **CI Workflow (`.github/workflows/ci.yml`):** Minimal `contents: read` permissions, 20-minute timeout, Python 3.12 + Node 24, Playwright `--with-deps`, Ruff lint/format, build, TypeScript lint, Pytest 80% coverage gate, and Compose build check. Passed cleanly on `main` (`run 49033208176`).

### Windows Portability & Reproducibility Findings (`Tested`)
- **O2 — Windows Launcher & `py` Dependency (`Start-ML-Audit.cmd:11-18`):** `Start-ML-Audit.cmd` checks `py -3.12 -m venv .venv` before falling back to `python`. On Windows systems where Python 3.12 is installed via `uv` or non-standard paths while a different system Python (e.g. `3.14.10`) is on `PATH`, `py -3.12` fails (`No suitable Python runtime found`) and the batch script does not fall back to `python` when `py.exe` exists without 3.12 registered.
- **O3 — Cross-Platform Lockfile (`dev.lock`, `requirements.lock`):** Generated via `uv pip compile` on Linux; installing `dev.lock` on Windows resolves platform-conditional transitive packages (`pywin32`, `colorama`) that are not pinned in `dev.lock`.
- **O4 — Windows Cold-Start Latency (`tests/test_browser.py:16, 26`):** Cold worker subprocess startup + pandas/sklearn/pyarrow imports on Windows exceeded Playwright's 18,000 ms timeout during the combined test suite, causing a flaky failure in `test_web` that passed on immediate rerun (56.03 s total test duration).
- **O5 — Package License Metadata Mismatch (`apps/chatgpt/package.json:4`):** Despite adding the root MIT `LICENSE` and updating `README.md` / `THIRD_PARTY_NOTICES.md`, `apps/chatgpt/package.json` still declares `"license": "UNLICENSED"`. (Frontend `apps/web/package.json` omits a license field, marked `"private": true`).

---

## 7. Prioritized Remediation Roadmap (Recommended Next Actions)

*(Per audit scope, no code modifications were made on `audit/project-audit`; implement in a separate PR if desired.)*

### P0 — Security & Operational Reliability
1. **Cross-platform worker resource limits (`apps/api/worker.py`):** Add memory/CPU guarding on Windows (e.g., Win32 Job Objects via `pywin32` or `psutil` RSS monitoring) so `RLIMIT_AS`/`RLIMIT_CPU` parity is not Linux-only.
2. **Resilient TTL sweeper (`apps/api/main.py:71-78`):** Wrap `cleanup()` inside `try/except Exception` with warning logging so a transient SQLite lock never kills workspace expiration.
3. **DNS/IP SSRF guard (`apps/chatgpt/server.py:122-168`):** Resolve hostnames prior to `httpx.stream` and reject loopback, private, link-local, and multicast IP ranges even for hosts in `MCP_FILE_HOSTS`.
4. **Encrypted/Ephemeral storage for sensitive deployments (`apps/api/main.py`):** Document or implement envelope encryption (Fernet/AES-GCM keyed by per-workspace secret or KMS) before accepting non-synthetic uploads outside a single-user local disk.

### P1 — ML Methodology & Reproducibility
5. **Configurable purge/horizon gap & null-preserving overlap (`packages/audit_core/profile.py`):** Add an optional temporal purge gap (`purge_seconds` / `purge_days`) to `L.time`, preserve nulls (via sentinel encoding) in `L.rows` overlap checks, and add Spearman + multivariate/tree probe leakage screening for `L.signal`.
6. **Calibration summary & metric CIs (`packages/audit_core/evaluation.py`, `drift.py`):** Report ECE and MCE in `E.prob`, add stratified/cluster bootstrap 95% CIs for ROC-AUC, PR-AUC, F1, Brier, and `D.performance` deltas, and switch `ks_2samp` to `method="auto"` (or warn explicitly on ties).
7. **Multi-seed & bidirectional robustness (`packages/audit_core/adapter.py`):** Support symmetric `+/-c.stress` perturbations and multi-seed averaging in `R.stress`, and optionally encode low-cardinality categoricals cleanly instead of skipping `Explainability`/`Robustness` whenever one non-numeric feature is present.

### P2 — Cross-Platform Ergonomics, CI & Metadata
8. **Fix `Start-ML-Audit.cmd` fallback & Playwright timeout (`Start-ML-Audit.cmd`, `tests/test_browser.py`):** Fall back to `uv python find 3.12` or `python` if `py -3.12` exits non-zero, and increase `test_web` initial audit wait timeout (e.g., 30,000 ms) for cold Windows workers.
9. **Align Compose & license metadata (`docker-compose.yml`, `apps/chatgpt/package.json`):** Add `pids_limit` and `healthcheck` to the `mcp` service, and align `apps/chatgpt/package.json` `"license"` with root `MIT`.
10. **Pin tunnel client version & checksum (`secure_tunnel.py`):** Add optional `--pinned-tag` / expected SHA-256 verification instead of trusting live GitHub release metadata dynamically.
